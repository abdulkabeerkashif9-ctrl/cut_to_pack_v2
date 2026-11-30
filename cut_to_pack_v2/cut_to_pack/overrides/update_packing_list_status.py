import frappe


def _linked_packing_lists(doc):
	return list({row.custom_packing_list for row in doc.items if row.custom_packing_list})


def _linked_multi_packing_lists(doc):
	return list({row.custom_multi_packing_list for row in doc.items if row.custom_multi_packing_list})


def _set_status(doctype, names, status):
	for name in names:
		frappe.db.set_value(doctype, name, "status", status)


def on_submit(doc, method=None):
	_set_status("Packing List", _linked_packing_lists(doc), "Delivered")
	_set_status("Multi Packing List", _linked_multi_packing_lists(doc), "Delivered")


def on_cancel(doc, method=None):
	_set_status("Packing List", _linked_packing_lists(doc), "Not Delivered")
	_set_status("Multi Packing List", _linked_multi_packing_lists(doc), "Not Delivered")
