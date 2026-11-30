import frappe

@frappe.whitelist()
def get_subcontracting_receipt_items(subcontracting_receipt):
    items = frappe.db.sql("""
        SELECT
            sri.item_code,
            sri.batch_no,
            sr.supplier,
            sri.qty,
            sri.custom_dia,
            sri.custom_gauge,
            sri.custom_color
        FROM `tabSubcontracting Receipt Item` sri
        INNER JOIN `tabSubcontracting Receipt` sr
            ON sri.parent = sr.name
        WHERE sri.parent = %(subcontracting_receipt)s
    """, {"subcontracting_receipt": subcontracting_receipt}, as_dict=True)

    return items