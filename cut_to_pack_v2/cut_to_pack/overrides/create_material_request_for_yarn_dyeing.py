import frappe
from frappe.utils import flt
from frappe import _
from cut_to_pack_v2.cut_to_pack.overrides.utils import get_price_list_by_item_code

@frappe.whitelist()
def create_material_request_for_yarn_dyeing(sales_order,schedule_date):
    """
    Create Material Request for Purchase from Inquiry Cost Sheet Garment
    based on Sales Order Items
    """
    mr = frappe.db.exists("Material Request", {
    "custom_sales_order": sales_order,
    "custom_request_for": "Yarn Dyeing",
    "docstatus": ["!=", 2]  # exclude cancelled
    })

    if mr:
        frappe.throw(
            _("Yarn Dyeing Material Request {0} already exists for this Sales Order.").format(
                frappe.bold(frappe.utils.get_link_to_form("Material Request", mr))
            )
        )

    if not sales_order:
        frappe.throw("Sales Order is required.")

    # Get Sales Order details
    so = frappe.get_doc("Sales Order", sales_order)
    customer = so.customer

    if not so.items:
        frappe.throw("No items found in Sales Order.")

    grouped_items = {}  # { yarn_item: total_qty }

    masters = set()
    for item in so.items:
        article_no = item.item_code
        so_qty     = flt(item.custom_ab_qty)

        # Fetch master Inquiry Cost Sheet Garment
        master = frappe.db.get_value(
            "Inquiry Cost Sheet Garment",
            {
                "is_active"  : 1,
                "docstatus"  : 1,
                "buyer_name" : customer,
                "article_no" : article_no
            },
            "name"
        )

        if not master:
            frappe.throw(
                f"No active Inquiry Cost Sheet Garment found for Article: <b>{article_no}</b> "
                f"and Buyer: <b>{customer}</b>."
            )

        # Fetch Job Costing Fabric child table
        masters.add(master)

        fabric_items = frappe.get_all(
            "Job Costing Fabric",
            filters={"parent": master},
            fields=["yarn_item", "yarn_qty"]
        )

        if not fabric_items:
            frappe.msgprint(
                f"No fabric items found in Cost Sheet: <b>{master}</b>. Skipping.",
                indicator="orange"
            )
            continue

        # Multiply qty and group by yarn_item
        for fabric in fabric_items:
            key        = (article_no, fabric.yarn_item)
            total_qty  = flt(fabric.yarn_qty) * so_qty

            grouped_items[key] = grouped_items.get(key, 0) + total_qty

    if not grouped_items:
        frappe.throw("No fabric items found to create Material Request.")

    # Create Material Request
    mr = frappe.new_doc("Material Request")
    mr.material_request_type = "Purchase"
    mr.company               = so.company
    mr.transaction_date      = frappe.utils.today()
    mr.custom_sales_order    = sales_order  # optional link field if exists
    mr.custom_request_for    = "Yarn Dyeing"
    mr.schedule_date = schedule_date or frappe.utils.today()
    mr.custom_customer       = so.customer
    mr.custom_po_no          = so.po_no
    mr.custom_merchandisers_name = so.custom_merchandisers_name
    mr.custom_buying_department = so.custom_buying_department
    mr.custom_article_no = so.custom_article_no
    mr.custom_style = so.custom_style
    mr.custom_product = so.custom_product
    mr.custom_inquiry_cost_sheet_garment = next(iter(masters)) if len(masters) == 1 else None

    for (article_no, yarn_item), yarn_qty in grouped_items.items():
        mr.append("items", {
            "item_code"  : yarn_item,
            "custom_article_no": article_no,
            "qty"        : round(float(yarn_qty)  * 2.2046),
            "schedule_date" : schedule_date or frappe.utils.today(),
            "uom"        : frappe.db.get_value("Item", yarn_item, "stock_uom"),
            "warehouse"  : frappe.db.get_single_value("Stock Settings", "default_warehouse"),
            "custom_price_list":get_price_list_by_item_code(yarn_item).get("price_list") or "",
            "rate":get_price_list_by_item_code(yarn_item).get("price_list_rate") or 0
        })

    mr.insert()

    return mr