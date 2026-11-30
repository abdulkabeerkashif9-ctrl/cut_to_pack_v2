# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, money_in_words


class MotifPurchaseOrder(Document):
	def before_insert(self):
		self.prepared_by = frappe.session.user

	def validate(self):
		self.set_missing_values()
		self.validate_contact_person()
		self.validate_items()
		self.calculate_totals()

	def before_submit(self):
		# Set before the submit db_update so it is persisted together with docstatus=1
		self.approved_by = frappe.session.user

	def set_missing_values(self):
		if not self.company:
			self.company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
				"Global Defaults", "default_company"
			)
		if not self.currency and self.company:
			self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		if not self.prepared_by:
			self.prepared_by = self.owner or frappe.session.user

	def validate_contact_person(self):
		if not (self.contact_person and self.supplier):
			return
		linked = frappe.db.exists(
			"Dynamic Link",
			{
				"parenttype": "Contact",
				"parent": self.contact_person,
				"link_doctype": "Supplier",
				"link_name": self.supplier,
			},
		)
		if not linked:
			frappe.throw(
				_("Contact {0} is not linked to Supplier {1}").format(
					frappe.bold(self.contact_person), frappe.bold(self.supplier)
				)
			)

	def validate_items(self):
		if not self.items:
			frappe.throw(_("Please add at least one item"))

		for row in self.items:
			if flt(row.cut_qty) <= 0:
				frappe.throw(_("Row #{0}: Cut Qty must be greater than zero").format(row.idx))
			if flt(row.rate_per_pcs) < 0:
				frappe.throw(_("Row #{0}: Rate / Pcs cannot be negative").format(row.idx))
			if not 0 <= flt(row.sales_tax_rate) <= 100:
				frappe.throw(_("Row #{0}: Sales Tax Rate must be between 0 and 100").format(row.idx))

	def calculate_totals(self):
		"""Calculate row amounts and document totals.

		Keep in sync with `calculate_totals` in motif_purchase_order.js.
		"""
		total_cut_qty = total_amount_ex_tax = total_sales_tax = 0.0

		for row in self.items:
			row.amount = flt(flt(row.cut_qty) * flt(row.rate_per_pcs), row.precision("amount"))
			row.sales_tax_amount = flt(
				row.amount * flt(row.sales_tax_rate) / 100, row.precision("sales_tax_amount")
			)
			row.amount_inc_tax = flt(row.amount + row.sales_tax_amount, row.precision("amount_inc_tax"))

			total_cut_qty += flt(row.cut_qty)
			total_amount_ex_tax += row.amount
			total_sales_tax += row.sales_tax_amount

		self.total_cut_qty = flt(total_cut_qty, self.precision("total_cut_qty"))
		self.total_amount_ex_tax = flt(total_amount_ex_tax, self.precision("total_amount_ex_tax"))
		self.total_sales_tax = flt(total_sales_tax, self.precision("total_sales_tax"))
		self.grand_total = flt(
			self.total_amount_ex_tax + self.total_sales_tax, self.precision("grand_total")
		)
		self.in_words = money_in_words(self.grand_total, self.currency)
