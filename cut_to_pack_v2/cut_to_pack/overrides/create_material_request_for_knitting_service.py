
import frappe
from frappe.utils import flt
from frappe import _
from cut_to_pack_v2.cut_to_pack.overrides.utils import get_price_list_by_item_code

@frappe.whitelist()
def create_material_request_for_knitting_service(sales_order, schedule_date):
    """
    Create Material Request for Purchase from Inquiry Cost Sheet Garment.
    - item_code in MR child  -> hardcoded "Knitting Services"
    - custom_fabric_item     -> item_code from Job Costing Fabric
    """
    mr = frappe.db.exists("Material Request", {
    "custom_sales_order": sales_order,
    "custom_request_for": "Knitting Services",
    "docstatus": ["!=", 2]  # exclude cancelled
    })

    if mr:
        frappe.throw(
            _("Knitting Service Material Request {0} already exists for this Sales Order.").format(
                frappe.bold(frappe.utils.get_link_to_form("Material Request", mr))
            )
        )
    settings = frappe.get_single("Cut To Pack Settings")
    if not sales_order:
        frappe.throw("Sales Order is required.")

    so       = frappe.get_doc("Sales Order", sales_order)
    customer = so.customer

    if not so.items:
        frappe.throw("No items found in Sales Order.")

    # key: fabric_item_code, value: total_qty
    grouped_items = {}
    yarn_items_by_article = {}   # article -> Job Costing Fabric rows of its cost sheet
    article_ab_qty = {}          # article -> total A+B qty over its Sales Order rows
    for row in so.items:
        article_ab_qty[row.item_code] = article_ab_qty.get(row.item_code, 0) + flt(row.custom_ab_qty)

    masters = set()
    for item in so.items:
        article_no = item.item_code
        so_qty     = flt(item.custom_ab_qty)

        master = frappe.db.get_value(
            "Inquiry Cost Sheet Garment",
            {
                "is_active"  : 1,
                "docstatus"  : 1,
                "buyer_name" : customer,
                "article_no" : article_no,
            },
            "name"
        )

        if not master:
            frappe.throw(
                f"No active Inquiry Cost Sheet Garment found for "
                f"Article: <b>{article_no}</b> and Buyer: <b>{customer}</b>."
            )

        masters.add(master)

        fabric_items = frappe.get_all(
            "Job Costing Fabric",
            filters={"parent": master},
            fields=["item_code","part", "yarn_qty","color"]   # item_code -> custom_fabric_item
        )

        yarn_items_by_article[article_no] = frappe.get_all(
            "Job Costing Fabric",
            filters={"parent": master},
            fields=["item_code", "item_name", "yarn_item", "ratio", "uom", "qty",
                    "rate", "amount", "rate_lbs", "pcs", "fabric_kg", "bags", "yarn_qty", "part","color"]
        )

        if not fabric_items:
            frappe.msgprint(
                f"No fabric items in Cost Sheet: <b>{master}</b>. Skipping.",
                indicator="orange"
            )
            continue

        for fabric in fabric_items:
            fabric_item_code = fabric.item_code
            part = fabric.part
            color = fabric.color
            key = (article_no, fabric_item_code, part, color)
            total_qty        = flt(fabric.yarn_qty) * so_qty
            grouped_items[key] = grouped_items.get(key, 0) + total_qty

        

    if not grouped_items:
        frappe.throw("No fabric items found to create Material Request.")

    default_warehouse = frappe.db.get_single_value("Stock Settings", "default_warehouse")
    service_uom       = frappe.db.get_value("Item", "Knitting Services", "stock_uom")
    schedule          = schedule_date or frappe.utils.today()

    mr                           = frappe.new_doc("Material Request")
    mr.material_request_type     = "Purchase"
    mr.company                   = so.company
    mr.transaction_date          = frappe.utils.today()
    mr.schedule_date             = schedule
    mr.custom_customer           = so.customer
    mr.custom_po_no              = so.po_no
    mr.custom_sales_order        = sales_order
    mr.custom_request_for        = "Knitting Services"
    mr.custom_merchandisers_name = so.custom_merchandisers_name
    mr.custom_buying_department = so.custom_buying_department
    mr.custom_article_no = so.custom_article_no
    mr.custom_style = so.custom_style
    mr.custom_product = so.custom_product
    mr.custom_inquiry_cost_sheet_garment = next(iter(masters)) if len(masters) == 1 else None
    

    for (article_no, fabric_item_code, part, color), qty in grouped_items.items():
        mr.append("items", {
            "item_code"          : "Knitting Services",  # hardcoded service item
            "custom_fabric_item" : fabric_item_code,     # from Job Costing Fabric.item_code
            "custom_article_no"  : article_no,
            "custom_part"        : part,
            "custom_color"       : color,                # from Job Costing Fabric.color        
            "qty"                : round(float(qty)-(float(qty)*(settings.knitting_deduction_percentage/100)),2),
            "schedule_date"      : schedule,
            "uom"                : service_uom,
            "warehouse"          : default_warehouse
            # "custom_price_list":get_price_list_by_item_code("Knitting Services").get("price_list") or "",
            # "rate":get_price_list_by_item_code("Knitting Services").get("price_list_rate") or 0
        })
        
    for article_no, yarn_items in yarn_items_by_article.items():
        total_ab_qty = article_ab_qty.get(article_no, 0)
        for row in yarn_items:
            mr.append("custom_yarn_detail", {
                "article": article_no,
                "item_code": row.item_code,
                "item_name": row.item_name,
                "yarn_item": row.yarn_item,
                "ratio": row.ratio,
                "uom": row.uom,
                "qty": row.qty,
                "rate": row.rate,
                "amount": row.amount,
                "rate_lbs": row.rate_lbs,
                "pcs": row.pcs,
                "fabric_kg": row.fabric_kg,
                "bags": row.bags,
                "yarn_qty": row.yarn_qty,
                "part": row.part,
                "req_yarn_qty": total_ab_qty * (row.yarn_qty or 0),
                "fabric_qty": round((total_ab_qty * (row.yarn_qty or 0)) - ((total_ab_qty * (row.yarn_qty or 0)) * (settings.knitting_deduction_percentage / 100)),2),
                "color": row.color,
            })

    mr.insert()
    return mr
