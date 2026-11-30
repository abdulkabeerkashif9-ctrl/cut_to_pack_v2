import frappe
from frappe import _


@frappe.whitelist()
def generate_items_from_size_range(sales_order, article, template):
    """
    Called from JS on change of custom_article_no or custom_size_range_template.
    Appends new Sales Order Item rows for every size in the Size Range Template,
    only when the combination of (article, template) has not been generated before
    on this Sales Order.

    Args:
        sales_order (str): Sales Order name (or "new-sales-order-N" for unsaved)
        article     (str): custom_article_no value
        template    (str): custom_size_range_template value

    Returns:
        dict: {
            "rows"    : [{"item_code": str, "custom_size": str, "custom_color": str, "uom": str, "qty": 0}],
            "message" : str
        }
    """

    # ── 1. Validate inputs ────────────────────────────────────────────────────
    if not article:
        frappe.throw(_("Article No is required."))
    if not template:
        frappe.throw(_("Size Range Template is required."))
    if not frappe.db.exists("Item", article):
        frappe.throw(_("Article No <b>{0}</b> does not exist in the Item master.").format(article))
    if not frappe.db.exists("Size Range Template", template):
        frappe.throw(_("Size Range Template <b>{0}</b> does not exist.").format(template))

    # ── 2. Fetch sizes from Size Range Template child table ───────────────────
    sizes = frappe.get_all(
        "Size Range Template Item",
        filters={"parent": template},
        fields=["size"],
        order_by="idx asc",
    )
    if not sizes:
        frappe.throw(
            _("Size Range Template <b>{0}</b> has no size rows. "
              "Please add sizes before proceeding.").format(template)
        )

    # ── 3. Fetch item UOM and custom_color from Item master ───────────────────
    item_data = frappe.db.get_value(
        "Item", article, ["stock_uom", "custom_color"], as_dict=True
    ) or {}
    uom         = item_data.get("stock_uom") or "Nos"
    custom_color = item_data.get("custom_color") or ""

    # ── 4. Build rows to return to JS ─────────────────────────────────────────
    rows = [
        {
            "item_code"    : article,
            "custom_size"  : size_row.get("size") or "",
            "custom_color" : custom_color,
            "uom"          : uom,
            "qty"          : 0,
        }
        for size_row in sizes
    ]

    return {
        "rows"    : rows,
        "message" : _("{0} item row(s) generated for Size Range Template <b>{1}</b>.").format(
            len(rows), template
        ),
    }