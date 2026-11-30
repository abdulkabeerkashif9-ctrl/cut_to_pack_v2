import frappe
from frappe.utils import flt


def update_delivery_note_totals(doc, method=None):
    """
    Hook: Delivery Note - validate / before_save

    For each row in `items`:
        custom_total_gross_weight = qty * gross_weight
        custom_total_carton       = qty * custom_pcs_per_ctn

    Then sums those across all rows and sets:
        doc.custom_total_gross_weight
        doc.custom_total_carton
    """
    total_gross_weight = 0.0
    total_carton = 0.0

    for item in doc.items:
        qty = flt(item.qty)

        item.custom_total_gross_weight = flt(
            qty * flt(item.gross_weight),
            item.precision("custom_total_gross_weight")
        )

        item.custom_total_carton = flt(
            qty / flt(item.custom_pcs_per_ctn),
            item.precision("custom_total_carton")
        )

        item.custom_total_gross_weight = flt(
            item.custom_total_carton * flt(item.gross_weight),
            item.precision("custom_total_gross_weight")
        )

        item.custom_net_weight_per_carton = flt(
            (item.custom_total_carton or 0) * flt((item.weight_per_unit or 0)),
            item.precision("custom_net_weight_per_carton")
        )

        total_gross_weight += item.custom_total_gross_weight
        total_carton += item.custom_total_carton

    doc.custom_total_gross_weight = flt(
        total_gross_weight, doc.precision("custom_total_gross_weight")
    )
    doc.custom_total_carton = flt(
        total_carton, doc.precision("custom_total_carton")
    )