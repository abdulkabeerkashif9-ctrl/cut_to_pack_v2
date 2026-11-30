import json

import frappe

from erpnext.stock.doctype.material_request.material_request import (
    make_purchase_order,
)


@frappe.whitelist()
def get_fabric_item_from_material_request(source_names, target_doc=None):

    if isinstance(source_names, str):
        source_names = json.loads(source_names)

    if not source_names:
        return

    po = None

    for mr in source_names:

        doc = frappe.get_doc("Material Request", mr)

        if doc.custom_request_for != "Yarn Dyeing":
            frappe.throw(f"{mr} is not a Yarn Dyeing Material Request.")

        po = make_purchase_order(mr, target_doc=po)
        
        po.custom_request_for = doc.custom_request_for
        
    return po