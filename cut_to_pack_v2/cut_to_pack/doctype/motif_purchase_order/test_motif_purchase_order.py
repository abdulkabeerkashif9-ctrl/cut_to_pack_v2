# Copyright (c) 2026, Safdar Ali and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase


def make_doc(items, currency="PKR"):
	return frappe.get_doc(
		{
			"doctype": "Motif Purchase Order",
			"currency": currency,
			"items": [
				{"item_code": "_Test Item", "cut_qty": q, "rate_per_pcs": r, "sales_tax_rate": t}
				for q, r, t in items
			],
		}
	)


class TestMotifPurchaseOrder(FrappeTestCase):
	def test_row_and_total_calculation(self):
		doc = make_doc([(100, 12.5, 18), (50, 20, 0)])
		doc.calculate_totals()

		r1, r2 = doc.items
		self.assertEqual(r1.amount, 1250)
		self.assertEqual(r1.sales_tax_amount, 225)
		self.assertEqual(r1.amount_inc_tax, 1475)
		self.assertEqual(r2.amount, 1000)
		self.assertEqual(r2.sales_tax_amount, 0)
		self.assertEqual(r2.amount_inc_tax, 1000)

		self.assertEqual(doc.total_cut_qty, 150)
		self.assertEqual(doc.total_amount_ex_tax, 2250)
		self.assertEqual(doc.total_sales_tax, 225)
		self.assertEqual(doc.grand_total, 2475)
		self.assertTrue(doc.in_words)

	def test_default_tax_rate_is_18(self):
		# Field defaults are applied by insert(); check the meta default directly
		default = frappe.get_meta("Motif Purchase Order Item").get_field("sales_tax_rate").default
		self.assertEqual(default, "18")

		doc = make_doc([(10, 10, 18)])
		doc.calculate_totals()
		self.assertEqual(doc.grand_total, 118)

	def test_item_validation(self):
		self.assertRaises(frappe.ValidationError, make_doc([(0, 10, 18)]).validate_items)
		self.assertRaises(frappe.ValidationError, make_doc([(5, -1, 18)]).validate_items)
		self.assertRaises(frappe.ValidationError, make_doc([(5, 1, 150)]).validate_items)
