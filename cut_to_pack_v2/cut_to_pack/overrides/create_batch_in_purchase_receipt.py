import re
import frappe


def create_batches_for_greige_lot(doc, method):
    """
    on_insert hook for Purchase Receipt.
    Creates one Batch per Purchase Receipt Item row (Lot-00001, Lot-00002, ...)
    and stamps custom_greige_lot_no + batch_no on that row.
    """
    if doc.custom_request_for != "Knitting Services":
        return
    for row in doc.items:
        # Safety guard: don't recreate if already set (e.g. on amended documents,
        # which copy child row values over from the original).
        if row.custom_greige_lot_no:
            continue

        batch_name = _get_next_lot_batch_name()

        batch = frappe.get_doc({
            "doctype": "Batch",
            "batch_id": batch_name,
            "item": row.custom_fabric_item,
            "reference_doctype": "Purchase Receipt",
            "reference_name": doc.name,
            "custom_dia": row.custom_dia,
            "custom_gauge": row.custom_gauge,
            "custom_gsm": row.custom_gsm,
            "custom_color": row.custom_color,
            "custom_finish_width": row.custom_finish_width,
        })
        batch.insert(ignore_permissions=True)

        # doc is already inserted at this point, so update the child row
        # directly in the DB instead of calling doc.save() (avoids re-triggering hooks)
        frappe.db.set_value(
            "Purchase Receipt Item",
            row.name,
            {
                "custom_greige_lot_no": batch.name
            },
            update_modified=False,
        )


def _get_next_lot_batch_name():
    """
    Looks up the last Lot-##### Batch and returns the next number in sequence.
    Uses SELECT ... FOR UPDATE to reduce (not fully eliminate) race conditions
    when two Purchase Receipts are inserted at nearly the same time.
    """
    last_batch = frappe.db.sql(
        """
        SELECT name FROM `tabBatch`
        WHERE name LIKE 'Lot-%%'
        ORDER BY creation DESC
        LIMIT 1
        FOR UPDATE
        """,
        as_dict=True,
    )

    if last_batch:
        match = re.search(r"(\d+)$", last_batch[0].name)
        next_num = int(match.group(1)) + 1 if match else 1
    else:
        next_num = 1

    return f"Lot-{next_num:05d}"