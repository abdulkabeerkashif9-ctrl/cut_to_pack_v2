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

@frappe.whitelist()
def get_rows_for_articles(selections):
    """
    Called from the "Select Articles" dialog on Sales Order.

    Args:
        selections (list | str): [{"article": str, "size_range_template": str}, ...]

    Returns:
        list: one row per (article, size), in the order the user entered them:
              {"item_code", "custom_size", "custom_color", "custom_style",
               "custom_size_range_template", "uom", "qty"}
    """
    selections = frappe.parse_json(selections) or []
    if not selections:
        frappe.throw(_("Please add at least one Article."))

    rows = []
    seen = set()
    for sel in selections:
        article  = (sel.get("article") or "").strip()
        template = (sel.get("size_range_template") or "").strip()
        if not article or not template:
            frappe.throw(_("Every row needs both an Article and a Size Range Template."))
        if (article, template) in seen:
            continue
        seen.add((article, template))

        if not frappe.db.exists("Item", article):
            frappe.throw(_("Article <b>{0}</b> does not exist in the Item master.").format(article))
        if not frappe.db.exists("Size Range Template", template):
            frappe.throw(_("Size Range Template <b>{0}</b> does not exist.").format(template))

        sizes = frappe.get_all(
            "Size Range Template Item",
            filters={"parent": template, "parenttype": "Size Range Template"},
            pluck="size",
            order_by="idx asc",
        )
        if not sizes:
            frappe.throw(
                _("Size Range Template <b>{0}</b> has no size rows. "
                  "Please add sizes before proceeding.").format(template)
            )

        item = frappe.db.get_value(
            "Item", article, ["stock_uom", "custom_color", "custom_style"], as_dict=True
        ) or {}

        for size in sizes:
            rows.append({
                "item_code"                  : article,
                "custom_size"                : size or "",
                "custom_color"               : item.get("custom_color") or "",
                "custom_style"               : item.get("custom_style") or "",
                "custom_size_range_template" : template,
                "uom"                        : item.get("stock_uom") or "Nos",
                "qty"                        : 0,
            })

    return rows


def sync_header_article(doc, method=None):
    """
    Sales Order validate hook.

    Articles are now picked per row (Select Articles button), so the header
    Article No only mirrors the items: it is set when every row has the same
    article, and cleared when the order holds more than one. Material Request
    and Purchase Order headers copy it, so single-article orders behave as before.
    """
    articles = {row.item_code for row in doc.items if row.item_code}
    article = articles.pop() if len(articles) == 1 else None
    if doc.get("custom_article_no") != article:
        doc.custom_article_no = article
        doc.custom_style = (
            frappe.db.get_value("Item", article, "custom_style") if article else None
        )
