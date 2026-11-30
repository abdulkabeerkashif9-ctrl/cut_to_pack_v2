# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.mapper import get_mapped_doc
from frappe.utils import flt

from erpnext.controllers.selling_controller import SellingController

# Fields on "Packing List" (the header/parent) that must never be copied onto
# the "Custom Invoice" header when pulling items in via "Get Items From > Packing List".
# Only item rows are meant to be fetched (header is filled in by the user).
PACKING_LIST_HEADER_FIELDS_TO_SKIP = [
	"date",
	"sales_order",
	"article",
	"style",
	"incoterm",
	"product_description",
	"sales_order_date",
	"sales_order_qty",
	"total_ctn",
	"total_pack_qty",
	"amended_from",
	"naming_series",
]

# Same idea for "Multi Packing List" header fields when pulling items in via
# "Get Items From > Multi Packing List".
MULTI_PACKING_LIST_HEADER_FIELDS_TO_SKIP = [
	"date",
	"status",
	"invoice_no",
	"total_ctn",
	"total_pack_qty",
	"total_cbm",
	"total_net_weight",
	"total_gross_weight",
	"amended_from",
	"naming_series",
]


class CustomInvoice(SellingController):
	def validate(self):
		super().validate()

		from erpnext.stock.doctype.packed_item.packed_item import make_packing_list

		make_packing_list(self)

		# erpnext only auto-calls these for a hardcoded list of doctype names
		# ("Sales Order", "Delivery Note", "Sales Invoice", "POS Invoice") inside
		# AccountsController.calculate_taxes_and_totals - "Custom Invoice" isn't in
		# that list, so the Sales Team commission/contribution numbers would
		# otherwise never be computed.
		self.calculate_commission()
		self.calculate_contribution()

		self.calculate_custom_totals()
		self.set_base_grand_total()

	def set_base_grand_total(self):
		"""erpnext's generic tax engine (calculate_taxes_and_totals) only uses the
		simple `grand_total * conversion_rate` formula for a hardcoded list of
		doctype names ("Sales Order", "Delivery Note", "Sales Invoice" etc.) and
		falls back to a Purchase-side "taxes_and_charges_added/deducted" formula
		for anything else - which "Custom Invoice" would otherwise hit since it isn't
		literally named "Delivery Note". Re-apply the same formula Delivery Note
		uses so totals match exactly."""
		self.base_grand_total = flt(
			flt(self.grand_total * self.conversion_rate, self.precision("base_grand_total"))
			if self.total_taxes_and_charges
			else self.base_net_total
		)
		self.set_total_in_words()

	def calculate_custom_totals(self):
		"""Recompute the carton / weight custom fields, same logic as Delivery Note's
		`update_delivery_note_totals` hook, kept in sync per item row and as document totals."""
		total_gross_weight = 0.0
		total_carton = 0.0
		total_net_weight = 0.0

		for item in self.items:
			if self.is_from_packing_list(item):
				# Carton / weight values were copied from the Packing List row, which
				# already computed them correctly (incl. loose cartons and carton
				# weight). Recomputing them here would overwrite them with
				# wrong or zero values, so only round them.
				for fieldname in (
					"custom_total_carton",
					"custom_total_gross_weight",
					"custom_net_weight_per_carton",
				):
					item.set(fieldname, flt(item.get(fieldname), item.precision(fieldname)))
			else:
				self.calculate_item_custom_totals(item)

			total_gross_weight += item.custom_total_gross_weight
			total_carton += item.custom_total_carton
			total_net_weight += item.custom_net_weight_per_carton

		self.custom_total_gross_weight = flt(total_gross_weight, self.precision("custom_total_gross_weight"))
		self.custom_total_carton = flt(total_carton, self.precision("custom_total_carton"))
		self.total_net_weight = flt(total_net_weight, self.precision("total_net_weight"))

	@staticmethod
	def is_from_packing_list(item):
		"""Rows pulled via "Get Items From > Packing List / Multi Packing List" carry
		the source document's header values (custom_pl_*); manually added rows don't."""
		return bool(
			item.custom_pl_no
			or item.custom_multi_packing_list
			or item.custom_pl_date
			or item.custom_pl_sales_order
		)

	@staticmethod
	def calculate_item_custom_totals(item):
		"""Derive carton / weight values for a manually added row."""
		pcs_per_ctn = flt(item.custom_pcs_per_ctn)

		item.custom_total_carton = (
			flt(flt(item.qty) / pcs_per_ctn, item.precision("custom_total_carton")) if pcs_per_ctn else 0.0
		)
		item.custom_total_gross_weight = flt(
			item.custom_total_carton * flt(item.gross_weight),
			item.precision("custom_total_gross_weight"),
		)
		# Only derive net weight when weight_per_unit is known; otherwise keep the
		# value already on the row (entered by hand) instead of wiping it to 0.
		if flt(item.weight_per_unit):
			item.custom_net_weight_per_carton = flt(
				item.custom_total_carton * flt(item.weight_per_unit),
				item.precision("custom_net_weight_per_carton"),
			)
		else:
			item.custom_net_weight_per_carton = flt(
				item.custom_net_weight_per_carton, item.precision("custom_net_weight_per_carton")
			)


@frappe.whitelist()
def make_custom_invoice_from_packing_list(source_name, target_doc=None):
	"""Pull Packing Detail rows from one or more submitted Packing List documents
	into Custom Invoice Item rows. Used by the "Get Items From > Packing List" button."""

	def update_item(source, target, source_parent):
		set_item_values_from_packing_detail(source, target)

		# Packing List master fields, repeated onto every item row pulled from it.
		target.custom_pl_no = source_parent.name
		target.custom_pl_date = source_parent.date
		target.custom_pl_sales_order = source_parent.sales_order
		target.custom_pl_article = source_parent.article
		target.custom_pl_style = source_parent.style
		target.custom_pl_incoterm = source_parent.incoterm
		target.custom_pl_product_description = source_parent.product_description
		target.custom_pl_sales_order_date = source_parent.sales_order_date
		target.custom_pl_sales_order_qty = source_parent.sales_order_qty
		target.custom_pl_total_ctn = source_parent.total_ctn
		target.custom_pl_total_pack_qty = source_parent.total_pack_qty

	def set_missing_values(source, target):
		# get_mapped_doc only copies the field values named in update_item above -
		# it never runs the standard item-defaulting logic, so uom/stock_uom/
		# conversion_factor (and other Item-master defaults) are left blank
		# unless we ask for them explicitly here.
		target.run_method("set_missing_values")
		target.run_method("calculate_taxes_and_totals")
		# Sum the pulled rows' cartons / weights into the header totals
		# (custom_total_carton etc.) so they show right away, before save.
		target.calculate_custom_totals()

	doclist = get_mapped_doc(
		"Packing List",
		source_name,
		{
			"Packing List": {
				"doctype": "Custom Invoice",
				"field_no_map": PACKING_LIST_HEADER_FIELDS_TO_SKIP,
				"validation": {"docstatus": ["=", 1]},
			},
			"Packing Detail": {
				"doctype": "Custom Invoice Item",
				"postprocess": update_item,
			},
		},
		target_doc,
		set_missing_values,
	)

	return doclist


@frappe.whitelist()
def make_custom_invoice_from_multi_packing_list(source_name, target_doc=None):
	"""Pull Multi Packing Detail rows from one or more submitted Multi Packing List
	documents into Custom Invoice Item rows. Used by the "Get Items From >
	Multi Packing List" button.

	Unlike Packing List, a Multi Packing List bundles several Sales Orders: the
	per-order values (article, style, incoterm, ...) live in its "Sales Orders"
	child table, so each item row takes them from the Sales Orders row matching
	its own sales_order."""

	def update_item(source, target, source_parent):
		set_item_values_from_packing_detail(source, target)

		so_row = next(
			(row for row in source_parent.sales_orders if row.sales_order == source.sales_order),
			None,
		) or frappe._dict()

		# custom_pl_no is a Link to "Packing List", so the Multi Packing List
		# reference goes into its own field.
		target.custom_multi_packing_list = source_parent.name
		target.custom_pl_date = source_parent.date
		target.custom_pl_sales_order = source.sales_order
		target.custom_pl_article = so_row.article
		target.custom_pl_style = so_row.style
		target.custom_pl_incoterm = so_row.incoterm
		target.custom_pl_product_description = so_row.product_description
		target.custom_pl_sales_order_date = so_row.sales_order_date
		target.custom_pl_sales_order_qty = so_row.sales_order_qty
		target.custom_pl_total_ctn = source_parent.total_ctn
		target.custom_pl_total_pack_qty = source_parent.total_pack_qty

	def set_missing_values(source, target):
		target.run_method("set_missing_values")
		target.run_method("calculate_taxes_and_totals")
		# Sum the pulled rows' cartons / weights into the header totals
		# (custom_total_carton etc.) so they show right away, before save.
		target.calculate_custom_totals()

	doclist = get_mapped_doc(
		"Multi Packing List",
		source_name,
		{
			"Multi Packing List": {
				"doctype": "Custom Invoice",
				"field_no_map": MULTI_PACKING_LIST_HEADER_FIELDS_TO_SKIP,
				"validation": {"docstatus": ["=", 1]},
			},
			"Multi Packing Detail": {
				"doctype": "Custom Invoice Item",
				"postprocess": update_item,
				"condition": lambda d: d.article,
			},
		},
		target_doc,
		set_missing_values,
	)

	return doclist


def set_item_values_from_packing_detail(source, target):
	"""Copy item / qty / carton / weight values from a Packing Detail or
	Multi Packing Detail row (both share these fields) onto a Custom Invoice Item."""
	target.item_code = source.article
	target.custom_size = source.size
	target.custom_style = source.style
	target.custom_color = source.color
	target.qty = source.pack_qty
	target.rate = source.rate
	target.custom_pcs_per_ctn = source.pcs_per_ctn
	target.custom_total_carton = flt(source.no_of_ctn) + flt(source.loose_ctn)
	target.gross_weight = source.weight_per_pcs
	target.custom_net_weight_per_carton = source.net_weight
	target.custom_total_gross_weight = source.gross_weight
	target.custom_pack_ctn = flt(source.no_of_ctn)
	target.custom_loose_ctn = flt(source.loose_ctn)
	target.custom_pack_qty = flt(source.pack_qty)
	target.custom_loose_qty = flt(source.loose_pcs)

	# Description is not fetched for pulled rows. set_missing_item_details only
	# fills fields that are None, so an empty string stops it from pulling the
	# Item master description (both here and again on save).
	target.description = ""
