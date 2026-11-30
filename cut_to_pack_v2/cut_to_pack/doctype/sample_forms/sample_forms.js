// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt

frappe.ui.form.on('Sample Forms', {
	refresh: function(frm) {
		if (frm.is_new() && frm.doc.amended_from && frm.doc.status !== "In Process") {
			frm.set_value("status", "In Process");
		}
		frm.set_query("fabric", function() {
			return {
				filters: {
					"item_group": "Fabric"
				}
			};
		});
		frm.set_query("sales_order", function() {
			return {
				filters: {
					"customer": frm.doc.customer,
					"docstatus": 1
				}
			};
		});
		frm.set_query("sample_type", function() {
			return {
				query: "cut_to_pack_v2.cut_to_pack.doctype.sample_forms.sample_forms.get_sample_types",
				filters: {
					"customer": frm.doc.customer,
					"request_no": frm.doc.request_no,
					"exclude": frm.is_new() ? null : frm.doc.name
				}
			};
		});
		add_sample_flow_buttons(frm);
	},
	customer: function(frm) {
		set_default_sample_type(frm);
	},
	request_no: function(frm) {
		set_default_sample_type(frm);
	},
	sample_type: function(frm) {
		set_target_date(frm);
	}
});

function add_sample_flow_buttons(frm) {
	if (frm.doc.docstatus !== 1 || !frm.doc.request_no) return;
	if (!["Approved", "Rejected"].includes(frm.doc.status)) return;

	frappe.call({
		method: "cut_to_pack_v2.cut_to_pack.doctype.sample_forms.sample_forms.get_sample_flow",
		args: { name: frm.doc.name },
		callback: function(r) {
			const flow = r.message || {};

			if (flow.next_sample_type) {
				const label = __("Next: {0}", [flow.next_sample_type]);
				if (flow.next_existing) {
					frm.add_custom_button(label, () => frappe.set_route("Form", "Sample Forms", flow.next_existing));
				} else {
					frm.add_custom_button(label, () => frappe.model.open_mapped_doc({
						method: "cut_to_pack_v2.cut_to_pack.doctype.sample_forms.sample_forms.make_next_sample_form",
						frm: frm
					}));
				}
				frm.change_custom_button_type(label, null, "primary");
			}

			if (flow.recreate_sample_type) {
				if (flow.recreate_existing) {
					frm.add_custom_button(__("Open Recreated: {0}", [flow.recreate_sample_type]),
						() => frappe.set_route("Form", "Sample Forms", flow.recreate_existing));
				} else {
					const label = __("Recreate: {0}", [flow.recreate_sample_type]);
					frm.add_custom_button(label, () => frappe.model.open_mapped_doc({
						method: "cut_to_pack_v2.cut_to_pack.doctype.sample_forms.sample_forms.make_recreated_sample_form",
						frm: frm
					}));
					frm.change_custom_button_type(label, null, "primary");
				}
			}
		}
	});
}

function set_default_sample_type(frm) {
	if (frm.doc.docstatus !== 0) return;
	if (!frm.doc.customer) {
		frm.set_value("sample_type", "");
		return;
	}

	frappe.call({
		method: "cut_to_pack_v2.cut_to_pack.doctype.sample_forms.sample_forms.get_default_sample_type",
		args: {
			customer: frm.doc.customer,
			request_no: frm.doc.request_no,
			exclude: frm.is_new() ? null : frm.doc.name
		},
		callback: function(r) {
			if (!r.message) {
				frm.set_value("sample_type", "");
				frappe.show_alert({
					message: __("No pending Sample Type in the Sample Routing of Customer {0}", [frm.doc.customer]),
					indicator: "orange"
				});
				return;
			}
			// sample_type trigger recalculates target_date
			frm.set_value("sample_type", r.message);
		}
	});
}

function set_target_date(frm) {
	if (!frm.doc.customer || !frm.doc.sample_type) return;

	frappe.call({
		method: "cut_to_pack_v2.cut_to_pack.doctype.sample_forms.sample_forms.get_routing_days",
		args: {
			customer: frm.doc.customer,
			sample_type: frm.doc.sample_type
		},
		callback: function(r) {
			if (r.message === null || r.message === undefined) return;
			frm.set_value("target_date", frappe.datetime.add_days(frappe.datetime.get_today(), r.message.days));
			frm.set_value("qty", r.message.qty);
		}
	});
}
