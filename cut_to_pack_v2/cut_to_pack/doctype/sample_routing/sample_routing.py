# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SampleRouting(Document):
	def validate(self):
		seen = set()
		for row in self.sample_routing_item:
			if row.sample_type in seen:
				frappe.throw(_("Row {0}: Sample Type {1} is already added").format(row.idx, frappe.bold(row.sample_type)))
			seen.add(row.sample_type)
