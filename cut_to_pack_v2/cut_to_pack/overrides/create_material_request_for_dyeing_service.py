import frappe
from frappe.utils import flt, today
from frappe import _
from cut_to_pack_v2.cut_to_pack.overrides.utils import get_price_list_by_item_code



@frappe.whitelist()
def create_material_request_for_dyeing_service(sales_order, schedule_date):
    """
    Create Material Request (Purchase) for Dyeing Services from Sales Order.
    Groups fabric items by (fabric_item_code, color) composite key.
    """
    if not sales_order:
        frappe.throw(_("Sales Order is required."))

    # Reuse variable name 'existing_mr' to avoid shadowing the new doc later
    existing_mr = frappe.db.exists("Material Request", {
        "custom_sales_order": sales_order,
        "custom_request_for": "Dyeing Services",
        "docstatus": ["!=", 2]
    })
    if existing_mr:
        frappe.throw(
            _("Dyeing Service Material Request {0} already exists for this Sales Order.").format(
                frappe.bold(frappe.utils.get_link_to_form("Material Request", existing_mr))
            )
        )

    so = frappe.get_doc("Sales Order", sales_order)
    if not so.items:
        frappe.throw(_("No items found in Sales Order."))

    # Load settings after validation to avoid unnecessary DB calls
    settings = frappe.get_single("Cut To Pack Settings")
    deduction_pct = flt(settings.dyeing_deduction_percentage)

    customer = so.customer

    # Group by (fabric_item_code, color) — composite key for color-wise rows
    grouped_items = {}  # key: (fabric_item_code, color), value: total_qty

    masters = set()
    for item in so.items:
        article_no = item.item_code
        so_qty = flt(item.custom_ab_qty)

        master = frappe.db.get_value(
            "Inquiry Cost Sheet Garment",
            {
                "is_active": 1,
                "docstatus": 1,
                "buyer_name": customer,
                "article_no": article_no,
            },
            "name"
        )
        if not master:
            frappe.throw(
                _("No active Inquiry Cost Sheet Garment found for "
                  "Article: <b>{0}</b> and Buyer: <b>{1}</b>.").format(article_no, customer)
            )

        masters.add(master)

        fabric_items = frappe.get_all(
            "Fabric Calculations",
            filters={"parent": master},
            fields=["item_code", "total_body_gross", "color"]
        )
        if not fabric_items:
            frappe.msgprint(
                _("No fabric items in Cost Sheet: <b>{0}</b>. Skipping.").format(master),
                indicator="orange"
            )
            continue

        for fabric in fabric_items:
            key = (article_no, fabric.item_code, fabric.color or "")
            qty = flt(fabric.total_body_gross) * so_qty
            grouped_items[key] = grouped_items.get(key, 0) + qty

    if not grouped_items:
        frappe.throw(_("No fabric items found to create Material Request."))

    default_warehouse = frappe.db.get_single_value("Stock Settings", "default_warehouse")
    # Fix: get UOM from "Dyeing Services", not "Knitting Services"
    service_uom = frappe.db.get_value("Item", "Dyeing Services", "stock_uom")
    schedule = schedule_date or today()

    mr = frappe.new_doc("Material Request")
    mr.material_request_type = "Purchase"
    mr.company = so.company
    mr.transaction_date = today()
    mr.schedule_date = schedule
    mr.custom_customer = so.customer
    mr.custom_po_no = so.po_no
    mr.custom_sales_order = sales_order
    mr.custom_request_for = "Dyeing Services"
    mr.custom_merchandisers_name = so.custom_merchandisers_name
    mr.custom_buying_department = so.custom_buying_department
    mr.custom_article_no = so.custom_article_no
    mr.custom_style = so.custom_style
    mr.custom_product = so.custom_product
    mr.custom_inquiry_cost_sheet_garment = next(iter(masters)) if len(masters) == 1 else None

    for (article_no, fabric_item_code, color), qty in grouped_items.items():
        deducted_qty = flt(qty) * (1 - deduction_pct / 100)
        mr.append("items", {
            "item_code": "Dyeing Services",
            "custom_article_no": article_no,
            "custom_fabric_item": fabric_item_code,
            "custom_color": color,           # store color on child row
            "qty": round(float(deducted_qty)),
            "schedule_date": schedule,
            "uom": service_uom,
            "warehouse": default_warehouse
            # "custom_price_list":get_price_list_by_item_code("Dyeing Services").get("price_list") or "",
            # "rate":get_price_list_by_item_code("Dyeing Services").get("price_list_rate") or 0
        })

    mr.insert()
    return mr