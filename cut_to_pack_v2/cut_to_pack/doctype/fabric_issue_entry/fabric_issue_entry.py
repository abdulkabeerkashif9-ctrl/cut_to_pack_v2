# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, cstr


class FabricIssueEntry(Document):
	def validate(self):
		self.validate_issued_qty()

	def on_submit(self):
		self.update_purchase_order_issued_qty(1)
		self.create_stock_entry_for_subcontractor()

	def on_cancel(self):
		self.update_purchase_order_issued_qty(-1)

	def calculate_dyed_fabric_qty(self):
		for item in self.fabric_issue_entry_item:
			item.dyed_fabric_qty = flt(item.qty) - (flt(item.qty) * flt(item.dyeing_wastage_percentage) / 100)

	def validate_issued_qty(self):
		# accumulate per Purchase Order Item so multiple rows against the same
		# fabric item in this document can't collectively over-issue it
		issued_in_doc = {}
		for item in self.fabric_issue_entry_item:
			po_item = get_matching_po_item(self.purchase_order_no, item.fabric_item, item.color, item.get("article"))
			if not po_item:
				continue

			already_used_in_doc = issued_in_doc.get(po_item.name, 0)
			available_qty = flt(po_item.qty) - flt(po_item.custom_issued_qty) - already_used_in_doc

			if flt(item.qty) > available_qty:
				frappe.throw(
					_("Row #{0}: Qty ({1}) for fabric item {2} exceeds the available qty ({3}) on Purchase Order {4}.").format(
						item.idx, item.qty, item.fabric_item, available_qty, self.purchase_order_no
					)
				)

			issued_in_doc[po_item.name] = already_used_in_doc + flt(item.qty)

	def update_purchase_order_issued_qty(self, multiplier):
		po_item_qty = {}
		for item in self.fabric_issue_entry_item:
			po_item = get_matching_po_item(self.purchase_order_no, item.fabric_item, item.color, item.get("article"))
			if not po_item:
				continue
			po_item_qty[po_item.name] = po_item_qty.get(po_item.name, 0) + flt(item.qty)

		for po_item_name, qty in po_item_qty.items():
			current_issued_qty = flt(frappe.db.get_value("Purchase Order Item", po_item_name, "custom_issued_qty"))
			frappe.db.set_value(
				"Purchase Order Item", po_item_name, "custom_issued_qty", current_issued_qty + (qty * multiplier)
			)


	def create_stock_entry_for_subcontractor(self):
		if not self.source_warehouse or not self.supplier_warehouse:
			frappe.throw(_("Source Warehouse and Supplier Warehouse are required to create a Stock Entry."))

		se = frappe.new_doc("Stock Entry")
		se.stock_entry_type = "Material Transfer"
		se.purpose = "Material Transfer"
		# se.purchase_order = self.purchase_order_no
		se.set_posting_time = 1
		se.posting_date = self.date
		se.custom_fabric_issue_entry = self.name

		for item in self.fabric_issue_entry_item:
			if not flt(item.qty):
				continue

			se_item = se.append("items", {})
			se_item.item_code = item.fabric_item
			se_item.qty = flt(item.qty)
			se_item.s_warehouse = self.source_warehouse
			se_item.t_warehouse = self.supplier_warehouse
			se_item.batch_no = item.lot_no
			se_item.use_serial_batch_fields = 1

		if not se.items:
			frappe.throw(_("No items with qty > 0 found to create Stock Entry."))

		se.insert(ignore_permissions=True)
		se.submit()

		frappe.msgprint(_("Stock Entry {0} created and submitted for subcontractor.").format(
			frappe.utils.get_link_to_form("Stock Entry", se.name)
		))


def get_matching_po_item(purchase_order, fabric_item, color=None, article=None):
	"""Find the Purchase Order Item row matching a Fabric Issue Entry Item's fabric_item + color.

	Treats None/empty color as equivalent so rows with an unset custom_color
	still match instead of silently returning nothing.
	"""
	if not purchase_order or not fabric_item:
		return None

	po_items = frappe.get_all(
		"Purchase Order Item",
		filters={"parent": purchase_order, "custom_fabric_item": fabric_item},
		fields=["name", "qty", "custom_issued_qty", "custom_color", "custom_article_no"],
	)

	# a combined (multi-article) PO can hold the same fabric + color once per article
	if article:
		same_article = [row for row in po_items if cstr(row.custom_article_no) == cstr(article)]
		if same_article:
			po_items = same_article

	if not po_items:
		return None

	target_color = cstr(color).strip()

	for row in po_items:
		if cstr(row.custom_color).strip() == target_color:
			return row

	# fallback: if there's exactly one PO row for this fabric_item, use it
	# even if the color values don't line up cleanly (avoids false negatives
	# from None vs "" mismatches when color isn't actually being varied)
	if len(po_items) == 1:
		return po_items[0]

	return None


@frappe.whitelist()
def get_available_qty(purchase_order, fabric_item, color, article=None):
	"""Available qty (Purchase Order Item.qty - custom_issued_qty) for client-side validation."""
	if not frappe.has_permission("Purchase Order", "read", purchase_order):
		frappe.throw(_("Not permitted"), frappe.PermissionError)

	po_item = get_matching_po_item(purchase_order, fabric_item, color, article)
	if not po_item:
		return 0

	return flt(po_item.qty) - flt(po_item.custom_issued_qty)


@frappe.whitelist()
def get_details_from_purchase_order(purchase_order):
	"""Fetch header and item details from a Dyeing Services Purchase Order to prefill a new Fabric Issue Entry."""
	if not purchase_order:
		frappe.throw(_("Purchase Order is required."))

	po = frappe.get_doc("Purchase Order", purchase_order)

	items = []
	for row in po.items:
		qty = flt(row.qty - row.custom_issued_qty)
		dyed_fabric = ""
		try:
			dyed_fabric = frappe.db.get_value("Item", row.custom_fabric_item, "custom_dyed_fabric") or ""
		except Exception:
			dyed_fabric = ""

		items.append({
			"fabric_item": row.custom_fabric_item,
			"color": row.custom_color,
			"article": row.custom_article_no if row.custom_article_no and frappe.db.exists("Article", row.custom_article_no) else "",
			"service_item": row.item_code,
			"dyed_fabric": dyed_fabric,
			"qty": qty
		})

	return {
		"date": frappe.utils.today(),
		"supplier": po.supplier,
		"supplier_warehouse": po.supplier_warehouse,
		"sales_order": po.custom_sales_order,
		"customer": po.custom_customer,
		"article": po.custom_article_no,
		"style": po.custom_style,
		"items": items,
	}