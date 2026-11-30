import frappe

@frappe.whitelist()
def get_fabric_calculations(article_no, sales_order,color=None):
    """
    Fetch Fabric Calculations from Inquery Cost Sheet Garment
    where is_active = 1 and article_no = article_no
    """
    if not article_no:
        return []

    master = frappe.db.get_value(
        "Inquiry Cost Sheet Garment",
        {"article_no": article_no, "is_active": 1},
        "name"
    )

    if not master:
        frappe.msgprint(
            f"No active Inquiry Cost Sheet Garment found for article: <b>{article_no}</b>",
            indicator="orange"
        )
        return []

    items = frappe.db.get_all(
        "Fabric Calculations",
        filters={"parent": master},
        fields=["item_code", "gsm", "body_gross"]
    )

    qty = frappe.db.sql("""
        SELECT COALESCE(SUM(qty), 0) as total_qty
        FROM `tabSales Order Item`
        WHERE parent = %(parent)s
        AND item_code = %(item_code)s
        AND custom_color = %(custom_color)s
        """, {
        "parent": sales_order,
        "item_code": article_no,
        "custom_color": color
    }, as_dict=True)

    qty = qty[0].total_qty if qty else 0

    return {"qty": qty, "items": items}