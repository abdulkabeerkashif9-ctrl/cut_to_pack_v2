import frappe
from frappe.utils import flt
from collections import defaultdict


def update_raw_material_consumption(doc, method):
    settings = frappe.get_single("Cut To Pack Settings")
    po_yarn_cache = {}
    new_rows = []

    # --- preserve manually entered lot_no before the table is cleared ---
    old_lots = defaultdict(list)
    for old in (doc.get("custom_raw_material_consumption") or []):
        if old.get("lot_no"):
            key = (
                old.get("article"),
                old.get("item_code"),
                old.get("yarn_item"),
                old.get("part"),
                old.get("color"),
                old.get("purchase_order"),
            )
            old_lots[key].append(old.get("lot_no"))
    # -------------------------------------------------------------------

    for pr_item in doc.items:
        po_no = pr_item.purchase_order
        fabric_item = pr_item.custom_fabric_item
        part = pr_item.custom_part
        color = pr_item.custom_color
        article = pr_item.get("custom_article_no")
        if not po_no or not fabric_item:
            continue
        if po_no not in po_yarn_cache:
            po_yarn_cache[po_no] = frappe.get_all(
                "Yarn Detail PO",
                filters={
                    "parent": po_no,
                    "parenttype": "Purchase Order",
                    "parentfield": "custom_yarn_detail_po",
                },
                fields=["article", "item_code", "yarn_item", "qty", "yarn_qty", "uom", "part", "ratio", "fabric_qty", "color"],
            )
        for yd in po_yarn_cache[po_no]:
            if yd.item_code != fabric_item or yd.part != part or yd.color != color:
                continue
            # several articles can share a fabric/part/color: only take this line's article
            if article and yd.article and yd.article != article:
                continue
            qty = flt(pr_item.qty)
            yarn_qty = flt(yd.yarn_qty)
            new_rows.append({
                "article": yd.article or article,
                "item_code": fabric_item,
                "yarn_item": yd.yarn_item,
                "qty": qty,
                "yarn_qty": yarn_qty,
                "uom": yd.uom,
                "part": yd.part,
                "purchase_order": po_no,
                "ratio": yd.ratio,
                "fabric_qty": yd.fabric_qty,
                "yarn_consumption_qty": round(
                    (qty * yd.ratio / 100) + ((qty * yd.ratio / 100) * settings.knitting_deduction_percentage / 100), 2
                ),
                "color": yd.color,
            })

    doc.set("custom_raw_material_consumption", [])
    for row in new_rows:
        # --- restore lot_no onto the matching rebuilt row ---
        key = (
            row.get("article"),
            row.get("item_code"),
            row.get("yarn_item"),
            row.get("part"),
            row.get("color"),
            row.get("purchase_order"),
        )
        if old_lots.get(key):
            row["lot_no"] = old_lots[key].pop(0)
        # ----------------------------------------------------
        doc.append("custom_raw_material_consumption", row)