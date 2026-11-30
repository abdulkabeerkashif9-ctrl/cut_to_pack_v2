# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt
import frappe
from frappe import _
from frappe.model.document import Document

class Article(Document):
	pass






# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _validate_sku_rows(doc):
    """Raise a hard error if any SKU row is missing required fields."""
    for idx, row in enumerate(doc.article_sku or [], start=1):
        missing = []
        if not (row.part_name or "").strip():
            missing.append("Part Name")
        if not (row.sku_no or "").strip():
            missing.append("SKU No")
        if not (row.color or "").strip():
            missing.append("Color")
        if missing:
            frappe.throw(
                _("Row {0} in Article SKU is missing: {1}. Please fill all required fields before saving.").format(
                    idx, ", ".join(missing)
                ),
                title=_("Incomplete SKU Row"),
            )


def _build_sku_item_code(article_code, sku_no, color, part_name):
    return f"{article_code}-{sku_no}-{color}-{part_name}"


def _item_field_map(doc):
    """
    Returns a dict of Item field → value for fields that must stay in sync
    with the Article master (everything except item_code and item_name).
    """
    return {
        "item_group"                       : doc.item_group,
        "stock_uom"                        : doc.default_uom,
        "is_stock_item"                    : doc.maintain_stock,
        "has_batch_no"                     : doc.has_batch_no,
        "description"                      : doc.article_description,
        "custom_color"                     : doc.color,
        "custom_gsm"                       : doc.gsm,
        "custom_style"                     : doc.style,
        "over_delivery_receipt_allowance"  : doc.odra_percent,
        "over_billing_allowance"           : doc.oba_percent,
        "custom_gross_weight"              : doc.gross_weight,
        "weight_per_unit"                  : doc.net_weight,
        "weight_uom"                       : doc.weight_uom,
    }


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def _create_or_update_parent_item(doc):
    """
    Creates the parent Item (article_code as item_code, article_name as
    item_name) if it doesn't exist, or updates all syncable fields if it does.
    item_code and item_name are never changed after creation.
    """
    item_code = doc.article_code
    if not item_code:
        frappe.throw(_("Article Code is mandatory."), title=_("Missing Article Code"))

    sync_fields = _item_field_map(doc)

    if frappe.db.exists("Item", item_code):
        # Update – never touch item_code / item_name
        item = frappe.get_doc("Item", item_code)
        changed = False
        for field, value in sync_fields.items():
            if item.get(field) != value:
                item.set(field, value)
                changed = True
        if changed:
            item.flags.ignore_permissions = True
            item.save()
    else:
        # Create
        item_name = doc.article_name
        if not item_name:
            frappe.throw(
                _("Article Name is mandatory – it will be used as the Item Name."),
                title=_("Missing Article Name"),
            )
        item = frappe.get_doc(
            {
                "doctype"   : "Item",
                "item_code" : item_code,
                "item_name" : item_name,
                **sync_fields,
            }
        )
        item.flags.ignore_permissions = True
        item.insert()


def _sync_sku_items(doc):
    """
    For every row in article_sku, create the child Item if it does not exist.
    Already-existing items are left untouched (create-missing-only policy).
    Raises on any incomplete row (validated earlier, but double-checked here).
    """
    article_code = doc.article_code
    parent_item  = frappe.get_doc("Item", article_code)

    created       = []
    already_exist = []

    for row in doc.article_sku or []:
        part_name = (row.part_name or "").strip()
        sku_no    = (row.sku_no    or "").strip()
        color     = (row.color     or "").strip()

        # Should never reach here (validated above), but be defensive
        if not (part_name and sku_no and color):
            frappe.throw(
                _("Incomplete SKU row detected during item sync. Save aborted."),
                title=_("Incomplete SKU Row"),
            )

        new_item_code = _build_sku_item_code(article_code, sku_no, color, part_name)

        if frappe.db.exists("Item", new_item_code):
            already_exist.append(new_item_code)
            continue

        sku_item = frappe.get_doc(
            {
                "doctype"     : "Item",
                "item_code"   : new_item_code,
                "item_name"   : new_item_code,
                "item_group"  : "SKU Items",
                "stock_uom"   : doc.default_uom or parent_item.stock_uom or "Nos",
                "is_stock_item": doc.maintain_stock,
                "has_batch_no": doc.has_batch_no,
                "custom_color": color,
                # Link back to parent Article / Item
                "custom_article_no": article_code,
            }
        )
        sku_item.flags.ignore_permissions = True
        sku_item.insert()
        created.append(new_item_code)

    frappe.db.commit()

    # Non-blocking summary message
    parts = []
    if created:
        parts.append(_("{0} SKU item(s) created").format(len(created)))
    if already_exist:
        parts.append(_("{0} already existed").format(len(already_exist)))
    if parts:
        frappe.msgprint(
            " · ".join(parts),
            title=_("SKU Item Sync"),
            indicator="green" if created else "blue",
            alert=True,
        )


# ---------------------------------------------------------------------------
# Frappe hooks
# ---------------------------------------------------------------------------

def on_update(doc, method=None):
    """
    Triggered on every save (doctype is NOT submittable).
    1. Validate all SKU rows – hard stop on any incomplete row.
    2. Create/update the parent Item.
    3. Create missing SKU Items.
    """
    _validate_sku_rows(doc)
    _create_or_update_parent_item(doc)
    _sync_sku_items(doc)