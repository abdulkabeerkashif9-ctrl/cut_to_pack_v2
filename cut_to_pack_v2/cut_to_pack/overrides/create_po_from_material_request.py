import frappe
from frappe import _
from frappe.utils import flt, nowdate
from erpnext.controllers.accounts_controller import get_taxes_and_charges

# Request types where the supplier is picked in a popup on "Create PO".
SERVICE_REQUEST_TYPES = ("Knitting Services", "Dyeing Services", "Printing Services")

# Request types whose PO rows carry the dyed fabric of the MR row's fabric item
# (printing is done on the dyed fabric, so it needs the same link as dyeing).
DYED_FABRIC_REQUEST_TYPES = ("Dyeing Services", "Printing Services")


@frappe.whitelist()
def create_po_from_material_request(material_request, supplier=None):
	"""
	Creates one Purchase Order per unique supplier (custom_price_list)
	from the items child table of a Material Request.

	Args:
		material_request (str): Name of the Material Request document.
		supplier (str, optional): For Knitting / Dyeing / Printing Services, the supplier
			chosen in the popup. It is written to custom_price_list on every
			item row before the POs are created.

	Returns:
		dict: {
			"created": [{"po_name": str, "supplier": str, "items_count": int}],
			"skipped_items": int,        # rows where custom_price_list was blank
			"fully_ordered_items": int,  # rows with no qty left to order
		}

	Several POs can be made from one Material Request. Each new PO only takes
	the qty not yet on another (draft or submitted, not cancelled) PO, so the
	MR item links stay in place and ERPNext's over-order check is not hit.
	"""
	mr_doc = frappe.get_doc("Material Request", material_request)

	if mr_doc.docstatus != 1:
		frappe.throw(_("Material Request {0} must be submitted before creating Purchase Orders.").format(material_request))

	if mr_doc.custom_request_for in SERVICE_REQUEST_TYPES:
		if not supplier:
			frappe.throw(_("Please select a Supplier for {0}.").format(mr_doc.custom_request_for))
		set_supplier_on_items(mr_doc, supplier)

	# ── 1. Group items by supplier ────────────────────────────────────────────
	supplier_items_map = {}   # { supplier_name: [(item_row, remaining_qty), ...] }
	skipped_count = 0
	fully_ordered_count = 0
	ordered_stock_qty = get_ordered_stock_qty(material_request)

	for item in mr_doc.items:
		supplier = (item.get("custom_price_list") or "").strip()

		if not supplier:
			skipped_count += 1
			continue

		remaining_qty = get_remaining_qty(item, ordered_stock_qty.get(item.name, 0))
		if remaining_qty <= 0:
			fully_ordered_count += 1
			continue

		supplier_items_map.setdefault(supplier, []).append((item, remaining_qty))

	if not supplier_items_map:
		if fully_ordered_count:
			frappe.throw(
				_("All items of Material Request {0} are already on Purchase Orders. "
				  "Nothing is left to order.").format(material_request)
			)
		frappe.throw(
			_("No items with a valid Supplier found. Please fill 'Supplier Name' on the items before creating POs.")
		)

	# ── 2. Validate that all custom_price_list exist in the Supplier master ──────
	invalid_suppliers = []
	for supplier in supplier_items_map:
		if not frappe.db.exists("Supplier", supplier):
			invalid_suppliers.append(supplier)

	if invalid_suppliers:
		frappe.throw(
			_("The following supplier(s) do not exist in the system: <b>{0}</b>. "
			  "Please create them first or correct the names.").format(", ".join(invalid_suppliers))
		)

	# ── 3. Create one PO per supplier ─────────────────────────────────────────
	created_pos = []

	for supplier, items in supplier_items_map.items():
		po = frappe.new_doc("Purchase Order")
		po.supplier          = supplier
		po.transaction_date  = nowdate()
		po.schedule_date     = mr_doc.schedule_date or nowdate()
		po.company           = mr_doc.company
		po.custom_customer   = mr_doc.custom_customer
		po.custom_merchandisers_name = mr_doc.custom_merchandisers_name
		po.custom_po_no      = mr_doc.custom_po_no
		po.custom_sales_order = mr_doc.custom_sales_order
		po.buying_price_list = frappe.db.get_value(
			"Buying Settings", None, "buying_price_list"
		) or "Standard Buying"

		# Carry the MR reference on the PO for traceability
		if hasattr(po, "custom_material_request"):
			po.custom_material_request = material_request

		po.custom_article_no = mr_doc.custom_article_no
		po.custom_style = mr_doc.custom_style
		po.custom_product = mr_doc.custom_product
		po.custom_request_for = mr_doc.custom_request_for
		for item_row, remaining_qty in items:
			dyed_fabric = ""
			if mr_doc.custom_request_for in DYED_FABRIC_REQUEST_TYPES and item_row.custom_fabric_item:
				dyed_fabric = frappe.db.get_value("Item", item_row.custom_fabric_item, "custom_dyed_fabric") or ""
			po_item = po.append("items", {})
			po_item.item_code          = item_row.item_code
			po_item.item_name          = item_row.item_name
			po_item.description        = item_row.description
			po_item.qty                = remaining_qty
			po_item.uom                = item_row.uom
			po_item.stock_uom          = item_row.stock_uom or item_row.uom
			po_item.conversion_factor  = item_row.conversion_factor or 1
			po_item.schedule_date      = item_row.schedule_date or mr_doc.schedule_date or nowdate()
			po_item.warehouse          = item_row.warehouse
			po_item.material_request   = material_request
			po_item.material_request_item = item_row.name
			po_item.custom_color       = item_row.custom_color
			po_item.custom_size        = item_row.custom_size
			po_item.custom_ean         = item_row.custom_ean
			po_item.rate    		   = item_row.rate
			po_item.custom_yarn_mill   = po.custom_yarn_mill
			po_item.custom_brooker     = po.custom_brooker
			po_item.custom_excess_percentage = get_excess_percentage(item_row.item_code)
			po_item.custom_article_no  = item_row.custom_article_no
			po_item.custom_fabric_item  = item_row.custom_fabric_item
			po_item.custom_part          = item_row.custom_part
			po_item.custom_dyed_fabric     = dyed_fabric


		if mr_doc.custom_request_for == "Knitting Services":
			for row in mr_doc.custom_yarn_detail:
				po.append("custom_yarn_detail_po", {
				"article": row.article,
				"item_code": row.item_code,
				"item_name": row.item_name,
				"yarn_item": row.yarn_item,
				"ratio": row.ratio,
				"uom": row.uom,	
				"qty": row.qty,
				"rate": row.rate,
				"amount": row.amount,
				"rate_lbs": row.rate_lbs,
				"pcs": row.pcs,
				"fabric_kg": row.fabric_kg,
				"bags": row.bags,
				"yarn_qty": row.yarn_qty,
				"part": row.part,
				"req_yarn_qty": row.req_yarn_qty,
				"fabric_qty": row.fabric_qty,
				"color": row.color,
        		})
	
		po.set_missing_values()
		set_taxes_from_supplier_tax_category(po)
		po.flags.ignore_permissions = True
		po.insert()

		created_pos.append({
			"po_name":     po.name,
			"supplier":    supplier,
			"items_count": len(items),
		})

	return {
		"created":             created_pos,
		"skipped_items":       skipped_count,
		"fully_ordered_items": fully_ordered_count,
	}


def get_ordered_stock_qty(material_request):
	"""
	Stock qty already on Purchase Orders for each Material Request Item,
	counting draft and submitted POs (cancelled ones are ignored).

	Returns:
		dict: { material_request_item: stock_qty }
	"""
	rows = frappe.db.sql(
		"""
		SELECT poi.material_request_item, SUM(poi.stock_qty) AS stock_qty
		FROM `tabPurchase Order Item` poi
		INNER JOIN `tabPurchase Order` po ON po.name = poi.parent
		WHERE poi.material_request = %s
			AND po.docstatus < 2
			AND IFNULL(poi.material_request_item, '') != ''
		GROUP BY poi.material_request_item
		""",
		material_request,
		as_dict=True,
	)
	return {row.material_request_item: flt(row.stock_qty) for row in rows}


def get_remaining_qty(item_row, ordered_stock_qty):
	"""Qty (in the MR item's UOM) not yet on any Purchase Order."""
	conversion_factor = flt(item_row.conversion_factor) or 1
	mr_stock_qty = flt(item_row.stock_qty) or flt(item_row.qty) * conversion_factor
	remaining_stock_qty = mr_stock_qty - flt(ordered_stock_qty)
	precision = item_row.precision("qty") or 3
	return flt(remaining_stock_qty / conversion_factor, precision)

def set_supplier_on_items(mr_doc, supplier):
	"""Validate the popup supplier and write it to custom_price_list on all MR items."""
	disabled = frappe.db.get_value("Supplier", supplier, "disabled")

	if disabled is None:
		frappe.throw(_("Supplier {0} does not exist.").format(supplier))
	if disabled:
		frappe.throw(_("Supplier {0} is disabled.").format(supplier))

	for item in mr_doc.items:
		item.custom_price_list = supplier
		item.db_set("custom_price_list", supplier, update_modified=False)


def get_excess_percentage(item_code):
	excess_percentage = frappe.db.get_value("Item", item_code, "custom_excess_percentage")
	if excess_percentage is None:
		excess_percentage = 0
	return excess_percentage


def set_taxes_from_supplier_tax_category(po):
	"""
	Copy the Supplier's Tax Category to the PO and fill the Taxes and Charges
	table from the Purchase Taxes and Charges Template linked to that category.
	If the Supplier has no Tax Category the PO is left without taxes; if no
	matching template exists, only the Tax Category is set.
	"""
	po.tax_category = None
	po.taxes_and_charges = None
	po.set("taxes", [])

	tax_category = frappe.db.get_value("Supplier", po.supplier, "tax_category")
	if not tax_category:
		return

	po.tax_category = tax_category

	template = get_purchase_tax_template(tax_category, po.company)
	if not template:
		return

	po.taxes_and_charges = template
	for tax in get_taxes_and_charges("Purchase Taxes and Charges Template", template) or []:
		po.append("taxes", tax)


def get_purchase_tax_template(tax_category, company):
	"""
	Pick the Purchase Taxes and Charges Template for a Tax Category:
	1. an enabled template of the company linked to that Tax Category,
	2. else the company's default template,
	3. else the company's only enabled template, if there is exactly one.
	"""
	doctype = "Purchase Taxes and Charges Template"
	filters = {"company": company, "disabled": 0}

	template = frappe.db.get_value(
		doctype, {**filters, "tax_category": tax_category}, "name",
		order_by="is_default desc, modified desc",
	)
	if template:
		return template

	template = frappe.db.get_value(doctype, {**filters, "is_default": 1}, "name")
	if template:
		return template

	templates = frappe.get_all(doctype, filters=filters, pluck="name", limit=2)
	return templates[0] if len(templates) == 1 else None
