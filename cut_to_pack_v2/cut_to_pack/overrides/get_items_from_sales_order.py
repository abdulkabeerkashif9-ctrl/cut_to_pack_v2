import frappe

@frappe.whitelist()
def get_items_from_sales_order(doctype, txt, searchfield, start, page_len, filters):
    sales_order = filters.get("sales_order_no")

    if not sales_order:
        return []

    return frappe.db.sql("""
        SELECT DISTINCT soi.item_code, soi.item_name
        FROM `tabSales Order Item` soi
        WHERE soi.parent = %(sales_order)s
          AND (soi.item_code LIKE %(txt)s OR soi.item_name LIKE %(txt)s)
        LIMIT %(page_len)s OFFSET %(start)s
    """, {
        "sales_order": sales_order,
        "txt": f"%{txt}%",
        "page_len": page_len,
        "start": start
    })