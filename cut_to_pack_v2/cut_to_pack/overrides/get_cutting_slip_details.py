import frappe

@frappe.whitelist()
def get_cutting_slip_details(cutting_slip):
    """
    Fetch sale_order_no from Cutting Slip,
    then fetch item details from Sales Order Item
    """
    if not cutting_slip:
        return {}

    # Step 1: Get sale_order_no from Cutting Slip
    sale_order_no = frappe.db.get_value(
        "Cutting Slip",
        cutting_slip,
        "sale_order_no"
    )

    if not sale_order_no:
        frappe.msgprint(
            f"No Sales Order found for Cutting Slip: <b>{cutting_slip}</b>",
            indicator="orange"
        )
        return {}

    # Step 2: Get article from Cutting Slip
    article = frappe.db.get_value(
        "Cutting Slip",
        cutting_slip,
        "article"
    )

    # Step 3: Fetch item details from Sales Order Item
    item_details = frappe.get_all(
        "Sales Order Item",
        filters={"parent": sale_order_no, "item_code": article},
        fields=["item_code", "custom_color", "custom_size", "custom_style"]
    )

    if not item_details:
        frappe.msgprint(
            f"No item details found in Sales Order: <b>{sale_order_no}</b>",
            indicator="orange"
        )
        return {}

    return item_details