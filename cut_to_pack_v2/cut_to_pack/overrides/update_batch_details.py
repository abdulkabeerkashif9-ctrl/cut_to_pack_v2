# subcontracting_receipt.py
import frappe

def custom_on_submit(doc, method):
    update_batch_details(doc)

def update_batch_details(doc):
    """Update Batch with custom fields from Subcontracting Receipt Items"""
    for item in doc.items:
        if not item.batch_no:
            continue

        batch = frappe.get_doc("Batch", item.batch_no)
        batch.custom_color        = item.custom_color
        batch.custom_dia          = item.custom_dia
        batch.custom_gauge        = item.custom_gauge
        batch.custom_finish_width = item.custom_finish_width
        batch.save(ignore_permissions=True)

    frappe.db.commit()