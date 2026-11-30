# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.desk.reportview import get_filters_cond
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.utils import flt, cint


class MultiPackingList(Document):
	def validate(self):
		self.validate_duplicate_sales_orders()
		self.calculate_packing_detail()
		self.calculate_totals()

		if not self.status:
			self.status = "Not Delivered"

	def validate_duplicate_sales_orders(self):
		seen = set()
		for row in self.sales_orders:
			if row.sales_order in seen:
				frappe.throw(_("Sales Order {0} has been added more than once in row {1}.").format(
					frappe.bold(row.sales_order), row.idx
				))
			seen.add(row.sales_order)

	def calculate_packing_detail(self):
		"""Mirror of the client-side calculations in multi_packing_list.js so a
		save (or an API/import write with no client script) produces the same
		numbers the user saw in the grid."""
		prepack_no_of_ctn = self.get_prepack_no_of_ctn()
		carton_counter = 0

		for row in self.packing_detail:
			no_of_ctn = flt(row.no_of_ctn)
			loose_ctn = flt(row.loose_ctn)

			if row.prepack:
				# Prepack rows share one no_of_ctn entered on a single row of the
				# group; every row's pack_qty is that shared no_of_ctn x its own
				# packing_average, instead of the pcs_per_ctn based formula.
				row.pack_qty = flt(prepack_no_of_ctn.get(row.prepack)) * flt(row.packing_average)
			else:
				row.pack_qty = flt(row.pcs_per_ctn) * (no_of_ctn + loose_ctn) + flt(row.loose_pcs)

			row.short_excess_percentage = (flt(row.pack_qty) / flt(row.qty) * 100) if flt(row.qty) else 0
			row.total_ctn = no_of_ctn + loose_ctn
			row.net_weight_total_ctn = no_of_ctn * flt(row.weight_per_ctn)
			row.gross_weight_total_ctn = no_of_ctn * flt(row.gross_weight_per_ctn)
			row.net_weight = flt(row.weight_per_pcs) * flt(row.pack_qty)
			row.ctn_weight = (no_of_ctn + loose_ctn) * flt(row.weight_per_ctn)
			row.gross_weight = flt(row.net_weight) + flt(row.ctn_weight)
			row.cbm = (flt(row.length_cm) * flt(row.width_cm) * flt(row.height_cm)) / 1000000

			ctn_count = cint(row.no_of_ctn)
			if ctn_count > 0:
				start = carton_counter + 1
				end = carton_counter + ctn_count
				row.carton_no_marking = str(start) if start == end else f"{start}-{end}"
				carton_counter = end
			else:
				row.carton_no_marking = ""

	def get_prepack_no_of_ctn(self):
		"""For each prepack, the single no_of_ctn shared by the whole group -
		taken from the first row of the group that carries a non-zero value."""
		shared = {}
		for row in self.packing_detail:
			if not row.prepack or shared.get(row.prepack):
				continue
			if flt(row.no_of_ctn):
				shared[row.prepack] = flt(row.no_of_ctn)

		return shared

	def calculate_totals(self):
		total_ctn = 0
		total_pack_qty = 0
		total_cbm = 0
		total_net_weight = 0
		total_gross_weight = 0

		for row in self.packing_detail:
			total_ctn += flt(row.no_of_ctn) + flt(row.loose_ctn)
			total_pack_qty += flt(row.pack_qty)
			total_cbm += flt(row.cbm)
			total_net_weight += flt(row.net_weight_total_ctn)
			total_gross_weight += flt(row.gross_weight_total_ctn)

		self.total_ctn = total_ctn
		self.total_pack_qty = total_pack_qty
		self.total_cbm = total_cbm
		self.total_net_weight = total_net_weight
		self.total_gross_weight = total_gross_weight


@frappe.whitelist()
def get_items_from_sales_orders(sales_orders):
	"""Fetch Sales Order Item rows from one or more Sales Orders to prefill
	Packing Detail when the Sales Orders table changes."""
	sales_orders = frappe.parse_json(sales_orders)
	sales_orders = [so for so in sales_orders if so]

	if not sales_orders:
		return []

	for sales_order in sales_orders:
		if not frappe.has_permission("Sales Order", "read", sales_order):
			frappe.throw(_("Not permitted"), frappe.PermissionError)

	rows = frappe.get_all(
		"Sales Order Item",
		filters={"parent": ["in", sales_orders]},
		fields=["name", "parent", "item_code", "custom_size", "custom_style", "custom_color", "qty", "rate", "packing_average"],
		order_by="idx",
	)

	return [
		{
			"sales_order": row.parent,
			"sales_order_item": row.name,
			"article": row.item_code,
			"size": row.custom_size,
			"style": row.custom_style,
			"color": row.custom_color,
			"qty": row.qty,
			"rate": row.rate,
			"packing_average": row.packing_average
		}
		for row in rows
	]


@frappe.whitelist()
def make_delivery_note(source_name, target_doc=None):
	def set_missing_values(source, target):
		target.run_method("set_missing_values")
		target.run_method("set_po_nos")
		target.run_method("calculate_taxes_and_totals")

	def update_item(source, target, source_parent):
		target.against_sales_order = source.sales_order
		target.custom_multi_packing_list = source_parent.name

	doc = get_mapped_doc(
		"Multi Packing List",
		source_name,
		{
			"Multi Packing List": {
				"doctype": "Delivery Note",
				"validation": {"docstatus": ["=", 1]},
			},
			"Multi Packing Detail": {
				"doctype": "Delivery Note Item",
				"field_map": {
					"article": "item_code",
					"size": "custom_size",
					"style": "custom_style",
					"color": "custom_color",
					"pack_qty": "qty",
					"rate": "rate",
					"sales_order_item": "so_detail",
					"no_of_ctn": "custom_total_carton",
					"total_ctn": "total_ctn",
					"pcs_per_ctn": "custom_pcs_per_ctn",
					"carton_no_marking": "custom_carton_no",
					"weight_per_pcs": "weight_per_pcs",
					"weight_per_ctn": "weight_per_ctn",
					"net_weight": "net_weight",
					"ctn_weight": "ctn_weight",
					"gross_weight": "gross_weight",
				},
				"postprocess": update_item,
				"condition": lambda d: d.article,
			},
		},
		target_doc,
		set_missing_values,
	)

	return doc


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def multi_packing_list_query(doctype, txt, searchfield, start, page_len, filters, as_dict=False):
	"""Search Multi Packing List records, optionally restricted to those whose
	Sales Orders all belong to a given customer. Used by the "Get Items From >
	Multi Packing List" button on Delivery Note, since Multi Packing List has
	no Customer field of its own (it can bundle Sales Orders from more than
	one customer)."""
	filters = dict(filters or {})
	customer = filters.pop("customer", None)

	conditions = []
	values = {"txt": f"%{txt}%", "start": start, "page_len": page_len}

	if customer:
		conditions.append("""
			exists (
				select 1 from `tabMulti Packing List Sales Order` mplso
				where mplso.parent = `tabMulti Packing List`.name
			)
			and not exists (
				select 1 from `tabMulti Packing List Sales Order` mplso
				inner join `tabSales Order` so on so.name = mplso.sales_order
				where mplso.parent = `tabMulti Packing List`.name
				and so.customer != %(customer)s
			)
		""")
		values["customer"] = customer

	return frappe.db.sql(
		"""
		select
			`tabMulti Packing List`.name as name,
			(
				select group_concat(distinct so.customer separator ', ')
				from `tabMulti Packing List Sales Order` mplso
				inner join `tabSales Order` so on so.name = mplso.sales_order
				where mplso.parent = `tabMulti Packing List`.name
			) as customer
		from `tabMulti Packing List`
		where `tabMulti Packing List`.name like %(txt)s
		{fcond}
		order by `tabMulti Packing List`.name desc
		limit %(page_len)s offset %(start)s
		""".format(fcond=get_filters_cond(doctype, filters, conditions)),
		values,
		as_dict=as_dict,
	)
