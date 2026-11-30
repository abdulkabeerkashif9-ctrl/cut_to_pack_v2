import frappe
from frappe import _


@frappe.whitelist()
def create_sku_items(item_code, sku_rows, item_group):
	"""
	Creates Item records from the custom_sku child table rows.

	Args:
	    item_code  (str)  : The parent Item's item_code (used as article_no).
	    sku_rows   (str)  : JSON-encoded list of dicts with keys:
	                        part_name, sku_no, color
	    item_group (str)  : Item Group to assign to every created item.

	Returns:
	    dict: { created: [...], already_exist: [...] }
	"""
	import json

	if isinstance(sku_rows, str):
		sku_rows = json.loads(sku_rows)

	if not sku_rows:
		frappe.throw(_("No SKU rows found to process."))

	# Fetch the parent item once – we need stock_uom at minimum
	parent_item = frappe.get_doc("Item", item_code)

	created = []
	already_exist = []

	for row in sku_rows:
		part_name = (row.get("part_name") or "").strip()
		sku_no    = (row.get("sku_no")    or "").strip()
		color     = (row.get("color")     or "").strip()

		if not (part_name and sku_no and color):
			frappe.msgprint(
				_("Skipping incomplete SKU row: part_name={0}, sku_no={1}, color={2}").format(
					part_name, sku_no, color
				),
				indicator="orange",
				alert=True,
			)
			continue

		new_item_code = f"{item_code}-{sku_no}-{color}-{part_name}"

		if frappe.db.exists("Item", new_item_code):
			already_exist.append(new_item_code)
			continue

		new_item = frappe.get_doc(
			{
				"doctype"    : "Item",
				"item_code"  : new_item_code,
				"item_name"  : new_item_code,
				"item_group" : item_group,
				"stock_uom"  : parent_item.stock_uom or "Nos",
				"is_stock_item": parent_item.is_stock_item,
				# Store the parent item_code as article_no
				"article_no" : item_code,
			}
		)
		new_item.insert(ignore_permissions=False)
		created.append(new_item_code)

	frappe.db.commit()

	return {"created": created, "already_exist": already_exist}