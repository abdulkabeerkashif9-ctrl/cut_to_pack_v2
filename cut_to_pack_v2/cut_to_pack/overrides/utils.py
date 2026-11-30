import frappe

def get_doctypes_by_field(doctype_name, field_name, field_value):
    """Fetch all matching documents based on a field filter."""
    return frappe.get_all(doctype_name, filters={field_name: field_value}, fields=["name", "docstatus", "amended_from"])


# def get_supplier_by_item_code(item_code):
#     if not item_code:
#         return None

#     result = frappe.db.sql("""
#         SELECT pi.supplier
#         FROM `tabPurchase Invoice Item` pii
#         INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
#         WHERE pii.item_code = %s
#           AND pi.docstatus = 1
#         ORDER BY pi.posting_date DESC, pi.creation DESC
#         LIMIT 1
#     """, item_code, as_dict=1)

#     return result[0].supplier if result else None

def get_price_list_by_item_code(item_code):
    if not item_code:
        return None

    result = frappe.db.sql("""
        SELECT price_list, price_list_rate
        FROM `tabItem Price`
        WHERE item_code = %s
        ORDER BY modified DESC
        LIMIT 1
    """, (item_code,), as_dict=True)

    return result[0] if result else {}




@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def custom_greige_lot_no_filter(doctype, txt, searchfield, start, page_len, filters):
    item_code = filters.get("item")
    color = filters.get("custom_color")
    warehouse = filters.get("warehouse")

    if not item_code or not color or not warehouse:
        return []

    return frappe.db.sql("""
        SELECT b.name, ROUND(SUM(sle.actual_qty), 2) AS qty
        FROM `tabBatch` b
        INNER JOIN `tabStock Ledger Entry` sle
            ON sle.batch_no = b.name
            AND sle.is_cancelled = 0
        WHERE b.item = %(item_code)s
            AND b.custom_color = %(color)s
            AND sle.warehouse = %(warehouse)s
            AND b.disabled = 0
            AND b.name LIKE %(txt)s
        GROUP BY b.name
        HAVING SUM(sle.actual_qty) > 0
        ORDER BY b.creation DESC
        LIMIT %(start)s, %(page_len)s
    """, {
        "item_code": item_code,
        "color": color,
        "warehouse": warehouse,
        "txt": f"%{txt}%",
        "start": start,
        "page_len": page_len,
    })