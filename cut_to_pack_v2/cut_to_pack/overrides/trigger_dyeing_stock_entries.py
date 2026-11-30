import frappe
from frappe import _
from frappe.utils import flt


@frappe.whitelist()
def trigger_dyeing_stock_entries(purchase_receipt):
    """
    Whitelisted entry point - call from the "Dyeing Entries" button on Purchase Receipt
    (shown when custom_request_for == "Dyeing Services").

    Creates one Stock Entry (Manufacture) per row in `items`:
      - consumes custom_fabric_item (qty + custom_dyeing_wastage_qty) from custom_supplier_warehouse
      - produces custom_dyed_fabric (qty) into set_warehouse

    Throws if any row is missing required data, or if Stock Entries have
    already been created for this Purchase Receipt.
    """
    doc = frappe.get_doc("Purchase Receipt", purchase_receipt)
    doc.check_permission("submit")

    if doc.custom_request_for != "Dyeing Services":
        frappe.throw(_("Dyeing Entries can only be created when Request For is 'Dyeing Services'"))

    if doc.docstatus != 1:
        frappe.throw(_("Purchase Receipt must be submitted before creating Dyeing Stock Entries"))

    # --- Duplicate-check guard ---
    existing = frappe.get_all(
        "Stock Entry",
        filters={
            "custom_purchase_receipt": doc.name,
            "docstatus": ["!=", 2],  # not cancelled
        },
        pluck="name",
    )
    if existing:
        frappe.throw(
            _("Dyeing Stock Entries have already been created for {0}: {1}").format(
                doc.name, ", ".join(existing)
            )
        )

    if not doc.set_warehouse:
        frappe.throw(_("Set the Accepted Warehouse on {0} before creating Dyeing Stock Entries").format(doc.name))

    if not doc.custom_supplier_warehouse:
        frappe.throw(
            _("No Supplier Warehouse set on {0} for raw materials - cannot create Dyeing Stock Entries").format(doc.name)
        )

    if not doc.items:
        frappe.msgprint(_("No item rows found - nothing to do"))
        return {"created": []}

    for row in doc.items:
        missing = [
            label
            for field, label in (
                ("custom_fabric_item", "Fabric Item"),
                ("custom_lot_no", "Lot No"),
                ("qty", "Qty"),
            )
            if not row.get(field)
        ]
        if missing:
            frappe.throw(
                _("Row {0}: missing {1}").format(row.idx, ", ".join(missing))
            )

    created = []
    for row in doc.items:
        se = create_dyeing_stock_entry(doc, row)
        se.insert(ignore_permissions=True)
        se.submit()
        created.append(se.name)

        print(f"Created Stock Entry {se.name} for PR row {row.idx} "
              f"(dyed fabric: {row.custom_dyed_fabric})")

    frappe.msgprint(_("Created Stock Entries: {0}").format(", ".join(created)))

    return {"created": created}


def create_dyeing_stock_entry(pr, row):
    se = frappe.new_doc("Stock Entry")
    se.stock_entry_type = "Manufacture"
    se.purpose = "Manufacture"
    se.company = pr.company
    se.posting_date = pr.posting_date
    se.posting_time = pr.posting_time

    # --- Link back to source PR for duplicate-check guard ---
    se.custom_purchase_receipt = pr.name

    # --- Raw fabric consumed ---
    se.append("items", {
        "item_code": row.custom_fabric_item,
        "qty": flt(row.qty) + flt(row.custom_dyeing_wastage_qty),
        "s_warehouse": pr.custom_supplier_warehouse,
        "batch_no": row.custom_lot_no,
        "use_serial_batch_fields": 1,
    })

    # --- Dyed fabric produced ---
    se.append("items", {
        "item_code": row.custom_fabric_item,
        "is_finished_item": 1,
        "qty": flt(row.qty),
        "batch_no": row.custom_lot_no,
        "t_warehouse": pr.set_warehouse,
        "use_serial_batch_fields": 1,
    })
    se.fg_completed_qty = flt(row.qty)

    # --- Additional cost from PR item amount ---
    if flt(row.amount):
        se.append("additional_costs", {
            "expense_account": get_default_expense_account(),
            "description": f"PR {pr.name} row {row.idx} ({row.custom_part or ''})",
            "amount": flt(row.amount),
        })


    return se


def get_default_expense_account():
    # DEFAULT: uses Company's Default Expense Account.
    # Change this if additional costs should post to a fixed/different account.
    account = frappe.get_single("Cut To Pack Settings")
    if not account.dyeing_payable:
        frappe.throw(
            _("Set a Default Dyeing Payable Account in Cut To Pack Settings")
        )
    return account.dyeing_payable