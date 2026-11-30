# purchase_receipt.py
import frappe

def on_submit(doc, method):
    update_batch_yarn_mill(doc)

def update_batch_yarn_mill(doc):
    """Set Purchase Receipt's custom_yarn_mill on Batches of its items"""
    if not doc.custom_yarn_mill:
        return

    batch_nos = {item.batch_no for item in doc.items if item.batch_no}
    for batch_no in batch_nos:
        frappe.db.set_value("Batch", batch_no, "custom_yarn_mill", doc.custom_yarn_mill)
