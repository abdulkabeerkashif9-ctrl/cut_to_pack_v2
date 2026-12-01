# ============================================================
# Frappe Whitelisted Python Function
# File: your_app/your_app/utils/fabric_material_request_utils.py
# ============================================================

import frappe
from frappe import _
from frappe.utils import flt, today
from cut_to_pack_v2.cut_to_pack.overrides.utils import get_price_list_by_item_code


@frappe.whitelist()
def create_material_request_for_other_accessories(sales_order, schedule_date):
    """
    Create Material Request of type Purchase from Job Costing Accessory
    child rows in Inquiry Cost Sheet Garment.
    - size_sensitive = 1 : no grouping (keep individual rows)
    - size_sensitive = 0 : group by item_code
    schedule_date is set by the user before calling this function.
    """
    # ── 0. Validate existance ────────────────────────────────────────────────────
    # mr = frappe.db.exists("Material Request", {
    # "custom_sales_order": sales_order,
    # "custom_request_for": "Accessories",
    # "docstatus": ["!=", 2]  # exclude cancelled
    # })

    # if mr:
    #     frappe.throw(
    #         _("Accessories Material Request {0} already exists for this Sales Order.").format(
    #             frappe.bold(frappe.utils.get_link_to_form("Material Request", mr))
    #         )
    #     )
    # ── 1. Validate input ────────────────────────────────────────────────────
    if not sales_order:
        frappe.throw(_("Sales Order is required."))

    if not schedule_date:
        frappe.throw(_("Schedule Date is required."))

    # ── 2. Load Sales Order ──────────────────────────────────────────────────
    so = frappe.get_doc("Sales Order", sales_order)

    if not so.customer:
        frappe.throw(_("Sales Order {0} has no Customer set.").format(sales_order))

    if not so.items:
        frappe.throw(_("No items found in Sales Order {0}.").format(sales_order))

    customer             = so.customer
    grouped_items        = {}   # { item_code: total_qty }  — non-size-sensitive
    size_sensitive_items = []   # flat list                 — size-sensitive

    # ── 3. Loop through SO items ─────────────────────────────────────────────
    masters = set()
    for item in so.items:
        article_no = item.item_code
        so_qty     = flt(item.qty)
        custom_size = item.custom_size
        custom_ean = item.custom_ean

        if not article_no or so_qty <= 0:
            continue

        # ── 4. Fetch matching Inquiry Cost Sheet Garment ─────────────────────
        master = frappe.db.get_value(
            "Inquiry Cost Sheet Garment",
            {
                "is_active":  1,
                "docstatus":  1,
                "buyer_name": customer,
                "article_no": article_no
            },
            "name"
        )

        if not master:
            frappe.throw(
                _(
                    "No active & submitted <b>Inquiry Cost Sheet Garment</b> found "
                    "for Article: <b>{0}</b> and Buyer: <b>{1}</b>."
                ).format(article_no, customer),
                title=_("Missing Cost Sheet")
            )

        # ── 5. Fetch Job Costing Accessory child rows ────────────────────────
        masters.add(master)

        accessory_items = frappe.get_all(
            "Other Job Costing Accessory",
            filters={"parent": master},
            fields=["item_code", "qty", "size_sensitive","excess_percentage"]
        )

        if not accessory_items:
            frappe.msgprint(
                _("No accessory items found in Cost Sheet <b>{0}</b>. Skipping.").format(master),
                indicator="orange"
            )
            continue

        # ── 6. Multiply qty and apply grouping logic ─────────────────────────
        for acc in accessory_items:
            raw_qty   = flt(acc.qty) * so_qty
            excess    = flt(acc.excess_percentage)
            total_qty = raw_qty + (raw_qty * excess / 100) if excess > 0 else raw_qty

            if total_qty <= 0:
                continue

            if flt(acc.size_sensitive) == 1:
                # size_sensitive checked — NO grouping, keep as individual row
                size_sensitive_items.append({
                    "article_no": article_no,
                    "item_code": acc.item_code,
                    "qty":       total_qty,
                    "custom_size": custom_size,
                    "custom_ean": custom_ean
                })
            else:
                # size_sensitive unchecked — GROUP by item_code
                key = (article_no, acc.item_code)
                grouped_items[key] = grouped_items.get(key, 0) + total_qty

    # ── 7. Validate we have something to request ─────────────────────────────
    if not grouped_items and not size_sensitive_items:
        frappe.throw(_("No accessory items found across all Cost Sheets for this Sales Order."))

    # ── 8. Fetch defaults once ───────────────────────────────────────────────
    default_warehouse = frappe.db.get_single_value("Stock Settings", "default_warehouse")

    # ── 9. Create Material Request ───────────────────────────────────────────
    mr = frappe.new_doc("Material Request")
    mr.material_request_type = "Purchase"
    mr.company               = so.company
    mr.transaction_date      = today()
    mr.schedule_date         = schedule_date
    mr.custom_sales_order    = sales_order 
    mr.custom_request_for    = "Accessories"
    mr.custom_customer       = so.customer
    mr.custom_po_no          = so.po_no

    mr.custom_merchandisers_name = so.custom_merchandisers_name
    mr.custom_buying_department = so.custom_buying_department
    mr.custom_article_no = so.custom_article_no
    mr.custom_style = so.custom_style
    mr.custom_product = so.custom_product
    mr.custom_inquiry_cost_sheet_garment = next(iter(masters)) if len(masters) == 1 else None
      # remove if field does not exist

    # Grouped rows (size_sensitive = 0)
    for (article_no, item_code), qty in grouped_items.items():
        mr.append("items", {
            "item_code":     item_code,
            "custom_article_no": article_no,
            "qty":           round(float(qty)),
            "schedule_date": schedule_date,
            "uom":           frappe.db.get_value("Item", item_code, "stock_uom"),
            "warehouse":     default_warehouse,
            "custom_size":   "All Sizes",
            "custom_price_list":get_price_list_by_item_code(item_code).get("price_list") or "",
            "rate":get_price_list_by_item_code(item_code).get("price_list_rate") or 0
        })

    # Individual rows (size_sensitive = 1)
    for acc in size_sensitive_items:
        mr.append("items", {
            "item_code":     acc["item_code"],
            "custom_article_no": acc["article_no"],
            "qty":           round(float(acc["qty"])),
            "custom_size":   acc["custom_size"],
            "custom_ean":    acc["custom_ean"],
            "schedule_date": schedule_date,
            "uom":           frappe.db.get_value("Item", acc["item_code"], "stock_uom"),
            "warehouse":     default_warehouse,
            "custom_price_list":get_price_list_by_item_code(acc["item_code"]).get("price_list") or "",
            "rate":get_price_list_by_item_code(acc["item_code"]).get("price_list_rate") or 0
        })

    mr.insert()

    return mr

