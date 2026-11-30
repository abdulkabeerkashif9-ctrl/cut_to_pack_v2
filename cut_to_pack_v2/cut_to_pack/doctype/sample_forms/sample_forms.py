# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, nowdate


class SampleForms(Document):
	def validate(self):
		self.validate_sample_type_in_routing()
		self.validate_duplicate_sample_type()
		self.validate_routing_sequence()

	def before_insert(self):
		if self.amended_from:
			# amending a cancelled (rejected) form recreates the same sample type
			self.status = "In Process"
			self.gate_outward_pass = None
			self.gate_outward_pass_date = None

	def before_submit(self):
		if self.status == "In Process":
			frappe.throw(_("Set Status to Approved or Rejected before submitting"))

	def before_cancel(self):
		self.validate_no_later_sample_forms()
		self.status = "Rejected"

	def validate_no_later_sample_forms(self):
		if not (self.request_no and self.sample_type):
			return

		sample_types = get_routing_sample_types(self.customer)
		if self.sample_type not in sample_types:
			return

		for later_type in sample_types[sample_types.index(self.sample_type) + 1 :]:
			existing = get_active_sample_form(self.request_no, later_type)
			if existing:
				frappe.throw(
					_("Cannot cancel: {0} ({1}) is already created from this sample. Cancel it first.").format(
						frappe.get_desk_link("Sample Forms", existing), frappe.bold(later_type)
					)
				)

	def validate_sample_type_in_routing(self):
		if not self.sample_type:
			return

		if self.sample_type not in get_routing_sample_types(self.customer):
			frappe.throw(
				_("Sample Type {0} is not in the Sample Routing of Customer {1}").format(
					frappe.bold(self.sample_type), frappe.bold(self.customer)
				)
			)

	def validate_duplicate_sample_type(self):
		if not (self.request_no and self.sample_type) or self.status == "Rejected":
			return

		existing = get_active_sample_form(self.request_no, self.sample_type, exclude=self.name)
		if existing:
			frappe.throw(
				_("Sample Form {0} already exists for Request No {1} and Sample Type {2}").format(
					frappe.get_desk_link("Sample Forms", existing),
					frappe.bold(self.request_no),
					frappe.bold(self.sample_type),
				)
			)

	def validate_routing_sequence(self):
		if not (self.request_no and self.sample_type):
			return

		sample_types = get_routing_sample_types(self.customer)
		position = sample_types.index(self.sample_type)
		if position == 0:
			return

		previous_type = sample_types[position - 1]
		if not frappe.db.exists(
			"Sample Forms",
			{
				"request_no": self.request_no,
				"sample_type": previous_type,
				"status": "Approved",
				"docstatus": 1,
			},
		):
			frappe.throw(
				_("Sample Type {0} must be Approved and submitted before creating {1}").format(
					frappe.bold(previous_type), frappe.bold(self.sample_type)
				)
			)


def get_routing_sample_types(customer):
	routing = frappe.db.get_value("Sample Routing", {"customer": customer}, "name")
	if not routing:
		return []

	return frappe.get_all(
		"Sample Routing Item",
		filters={"parenttype": "Sample Routing", "parent": routing},
		pluck="sample_type",
		order_by="idx asc",
	)


def get_active_sample_form(request_no, sample_type, exclude=None):
	filters = {
		"request_no": request_no,
		"sample_type": sample_type,
		"docstatus": ["<", 2],
		"status": ["!=", "Rejected"],
	}
	if exclude:
		filters["name"] = ["!=", exclude]

	return frappe.db.get_value("Sample Forms", filters, "name")


def get_next_sample_type(doc):
	sample_types = get_routing_sample_types(doc.customer)
	if doc.sample_type not in sample_types:
		return None

	position = sample_types.index(doc.sample_type)
	if position + 1 < len(sample_types):
		return sample_types[position + 1]


@frappe.whitelist()
def get_sample_flow(name):
	doc = frappe.get_doc("Sample Forms", name)
	doc.check_permission("read")

	flow = {}
	if doc.docstatus != 1 or not doc.request_no:
		return flow

	if doc.status == "Approved":
		next_type = get_next_sample_type(doc)
		if next_type:
			flow["next_sample_type"] = next_type
			flow["next_existing"] = get_active_sample_form(doc.request_no, next_type)
	elif doc.status == "Rejected":
		flow["recreate_sample_type"] = doc.sample_type
		flow["recreate_existing"] = get_active_sample_form(doc.request_no, doc.sample_type)

	return flow


@frappe.whitelist()
def make_next_sample_form(source_name):
	source = frappe.get_doc("Sample Forms", source_name)
	source.check_permission("read")

	if source.docstatus != 1 or source.status != "Approved":
		frappe.throw(_("Next Sample Form can only be created from an Approved and submitted Sample Form"))

	next_type = get_next_sample_type(source)
	if not next_type:
		frappe.throw(_("No next Sample Type in the Sample Routing of Customer {0}").format(frappe.bold(source.customer)))

	return copy_sample_form(source, next_type, with_items=True)


@frappe.whitelist()
def make_recreated_sample_form(source_name):
	source = frappe.get_doc("Sample Forms", source_name)
	source.check_permission("read")

	if source.docstatus != 1 or source.status != "Rejected":
		frappe.throw(_("Only a Rejected and submitted Sample Form can be recreated"))

	return copy_sample_form(source, source.sample_type, with_items=False)


def copy_sample_form(source, sample_type, with_items):
	doc = frappe.copy_doc(source)
	doc.sample_type = sample_type
	doc.status = "In Process"
	doc.gate_outward_pass = None
	doc.gate_outward_pass_date = None
	if not with_items:
		doc.sample_forms_item = []

	days = get_routing_days(doc.customer, sample_type)
	doc.target_date = add_days(nowdate(), days.days) if days is not None else None
	doc.qty = days.qty if days is not None else None

	# copy_doc only sets __islocal; without __unsaved the desk treats the form as clean and refuses to save
	doc.set("__unsaved", 1)

	return doc


@frappe.whitelist()
def get_routing_days(customer, sample_type):
	routing = frappe.db.get_value("Sample Routing", {"customer": customer}, "name")
	if not routing:
		return None

	return frappe.db.get_value(
		"Sample Routing Item",
		{"parenttype": "Sample Routing", "parent": routing, "sample_type": sample_type},
		["days", "qty"],
		as_dict=True,
	)


def get_allowed_sample_types(customer, request_no=None, exclude=None):
	"""Routing sample types (in routing order) that a Sample Form can currently be created for."""
	sample_types = get_routing_sample_types(customer)
	if not request_no:
		return sample_types

	allowed = []
	previous_approved = True
	for sample_type in sample_types:
		if not previous_approved:
			break
		if not get_active_sample_form(request_no, sample_type, exclude=exclude):
			allowed.append(sample_type)
		previous_approved = frappe.db.exists(
			"Sample Forms",
			{"request_no": request_no, "sample_type": sample_type, "status": "Approved", "docstatus": 1},
		)

	return allowed


@frappe.whitelist()
def get_default_sample_type(customer, request_no=None, exclude=None):
	allowed = get_allowed_sample_types(customer, request_no, exclude)
	return allowed[0] if allowed else None


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_sample_types(doctype, txt, searchfield, start, page_len, filters):
	customer = filters.get("customer")
	if not customer:
		return []

	allowed = get_allowed_sample_types(customer, filters.get("request_no"), filters.get("exclude"))
	matched = [[sample_type] for sample_type in allowed if (txt or "").lower() in sample_type.lower()]
	return matched[start : start + page_len]
