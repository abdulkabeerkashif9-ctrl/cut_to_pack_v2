import frappe
from frappe import _
from frappe.utils import flt


@frappe.whitelist()
def trigger_knitting_stock_entries(purchase_receipt):
    """
    Whitelisted entry point - call from a button on Purchase Receipt.
    Creates one Stock Entry (Manufacture) per finished item row in `items`,
    consuming raw materials matched from `custom_raw_material_consumption`
    via (custom_fabric_item, custom_part) == (item_code, part).

    Throws if Stock Entries have already been created for this PR.
    Returns a dict summary so the client script can show results.
    """
    doc = frappe.get_doc("Purchase Receipt", purchase_receipt)
    doc.check_permission("submit")

    if doc.docstatus != 1:
        frappe.throw(_("Purchase Receipt must be submitted before creating Manufacture Stock Entries"))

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
            _("Manufacture Stock Entries have already been created for {0}: {1}").format(
                doc.name, ", ".join(existing)
            )
        )

    rm_warehouse = doc.custom_supplier_warehouse
    if not rm_warehouse:
        frappe.throw(
            _("No Supplier Warehouse set for Supplier {0} for raw materials - cannot auto-create Manufacture Stock Entries").format(doc.supplier)
        )

    if not doc.get("custom_raw_material_consumption"):
        frappe.msgprint(_("No Raw Material Consumption rows found - nothing to do"))
        return {"created": [], "skipped": []}

    created = []
    skipped = []

    for fg_row in doc.items:
        if not fg_row.custom_fabric_item or not fg_row.custom_part:
            continue

        raw_materials = [
            rm for rm in doc.custom_raw_material_consumption
            if rm.item_code == fg_row.custom_fabric_item
            and rm.part == fg_row.custom_part
            and (not fg_row.get("custom_article_no") or not rm.get("article")
                 or rm.article == fg_row.custom_article_no)
        ]

        if not raw_materials:
            # DEFAULT: skip row silently if no raw material match found.
            # Change to frappe.throw() below if this should hard-stop instead.
            print(f"[Raw Material Consumption] No match for PR row {fg_row.idx} "
                  f"(custom_fabric_item={fg_row.custom_fabric_item}, "
                  f"custom_part={fg_row.custom_part}) - skipping Stock Entry creation")
            skipped.append(fg_row.idx)
            continue

        se = create_manufacture_stock_entries(doc, fg_row, raw_materials, rm_warehouse)
        se.insert(ignore_permissions=True)
        se.submit()
        created.append(se.name)

        print(f"Created Stock Entry {se.name} for PR row {fg_row.idx} "
              f"(finished item: {fg_row.custom_fabric_item})")

    if not created:
        frappe.msgprint(_("No Stock Entries were created - check raw material matches"))
    else:
        frappe.msgprint(_("Created Stock Entries: {0}").format(", ".join(created)))

    return {"created": created, "skipped": skipped}



def create_manufacture_stock_entries(pr, fg_row, raw_materials, rm_warehouse):
    se = frappe.new_doc("Stock Entry")
    se.stock_entry_type = "Manufacture"
    se.purpose = "Manufacture"
    se.company = pr.company
    se.set_posting_time = 1  # without this, ERPNext resets posting date/time to now
    se.posting_date = pr.posting_date
    se.posting_time = pr.posting_time

    # --- Link back to source PR row for duplicate-check guard ---
    se.custom_purchase_receipt = pr.name
    se.custom_pr_row = fg_row.idx

    # --- Raw materials consumed ---
    for rm in raw_materials:
        if not rm.yarn_item:
            continue
        
        item = frappe.get_doc("Item", rm.yarn_item)
        if item.is_stock_item:
            se.append("items", {
                "item_code": rm.yarn_item,
                "qty": flt(rm.yarn_consumption_qty) * 2.2046 if item.stock_uom == "Lbs" else flt(rm.yarn_consumption_qty),
                "s_warehouse": rm_warehouse,
                "is_finished_item": 0,
                # "allow_zero_valuation_rate": 1,
                "use_serial_batch_fields": 1,
                "batch_no": rm.lot_no,
            })

    # --- Finished item produced ---
    se.append("items", {
        "item_code": fg_row.custom_fabric_item,
        "qty": flt(fg_row.qty),
        "t_warehouse": fg_row.warehouse,
        "is_finished_item": 1,
        "use_serial_batch_fields": 1,
        "batch_no": fg_row.custom_greige_lot_no,
    })
    se.fg_completed_qty = flt(fg_row.qty)

    # --- Additional cost from PR item amount ---
    if flt(fg_row.amount):
        se.append("additional_costs", {
            "expense_account": get_default_expense_account(),
            "description": f"PR {pr.name} row {fg_row.idx} ({fg_row.custom_part or ''})",
            "amount": flt(fg_row.amount),
        })

    return se


def get_default_expense_account():
    # DEFAULT: uses Company's Default Expense Account.
    # Change this if additional costs should post to a fixed/different account.
    account = frappe.get_single("Cut To Pack Settings")
    if not account.knitting_payable:
        frappe.throw(
            _("Set a Default Knitting Payable Account in Cut To Pack Settings")
        )
    return account.knitting_payable