// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt

{% include 'erpnext/selling/sales_common.js' %};

// The included sales_common.js (and the taxes-and-charges-template snippet it
// pulls in) hardcode `cur_frm.cscript.tax_table = "Sales Taxes and Charges"`.
// Custom Invoice uses its own renamed child table, so point it there instead —
// this is what wires up the tax row (rate/tax_amount/row_id) change triggers
// in erpnext's TransactionController to the correct child doctype.
cur_frm.cscript.tax_table = "Custom Invoice Taxes and Charges";

frappe.provide("erpnext.selling");

frappe.ui.form.on("Custom Invoice", {
	setup(frm) {
		frm.set_df_property("packed_items", "cannot_add_rows", true);
		frm.set_df_property("packed_items", "cannot_delete_rows", true);
	},
});

frappe.ui.form.on("Custom Invoice Item", {
	custom_total_carton(frm) {
		calculate_custom_totals(frm);
	},
	custom_total_gross_weight(frm) {
		calculate_custom_totals(frm);
	},
	custom_net_weight_per_carton(frm) {
		calculate_custom_totals(frm);
	},
	items_remove(frm) {
		calculate_custom_totals(frm);
	},
	expense_account(frm, cdt, cdn) {
		const d = locals[cdt][cdn];
		frm.update_in_all_rows("items", "expense_account", d.expense_account);
	},
	cost_center(frm, cdt, cdn) {
		const d = locals[cdt][cdn];
		frm.update_in_all_rows("items", "cost_center", d.cost_center);
	},
});

// Client-side mirror of CustomInvoice.calculate_custom_totals (header sums only)
// so the master Total Carton / weights follow row edits and deletions live;
// the server recomputes them again on save.
function calculate_custom_totals(frm) {
	let total_carton = 0;
	let total_gross_weight = 0;
	let total_net_weight = 0;

	(frm.doc.items || []).forEach((row) => {
		total_carton += flt(row.custom_total_carton);
		total_gross_weight += flt(row.custom_total_gross_weight);
		total_net_weight += flt(row.custom_net_weight_per_carton);
	});

	frm.set_value("custom_total_carton", flt(total_carton, precision("custom_total_carton")));
	frm.set_value("custom_total_gross_weight", flt(total_gross_weight, precision("custom_total_gross_weight")));
	frm.set_value("total_net_weight", flt(total_net_weight, precision("total_net_weight")));
}

erpnext.selling.CustomInvoiceController = class CustomInvoiceController extends (
	erpnext.selling.SellingController
) {
	refresh(doc, dt, dn) {
		super.refresh(doc, dt, dn);

		const me = this;

		if (this.frm.doc.docstatus === 0) {
			this.frm.add_custom_button(
				__("Packing List"),
				function () {
					erpnext.utils.map_current_doc({
						method:
							"cut_to_pack_v2.cut_to_pack.doctype.custom_invoice.custom_invoice.make_custom_invoice_from_packing_list",
						source_doctype: "Packing List",
						target: me.frm,
						date_field: "date",
						setters: {
							sales_order: undefined,
						},
						get_query_filters: {
							docstatus: 1,
						},
					});
				},
				__("Get Items From")
			);

			this.frm.add_custom_button(
				__("Multi Packing List"),
				function () {
					// Multi Packing List has no Customer field of its own (it can
					// bundle Sales Orders from more than one customer), so the
					// customer filter is resolved server-side via a custom search
					// query over its Sales Orders child table. Passing `setters` as
					// an array shows a Customer filter in the dialog and adds a
					// "Customer" column to the results.
					erpnext.utils.map_current_doc({
						method:
							"cut_to_pack_v2.cut_to_pack.doctype.custom_invoice.custom_invoice.make_custom_invoice_from_multi_packing_list",
						source_doctype: "Multi Packing List",
						target: me.frm,
						date_field: "date",
						setters: [
							{
								fieldtype: "Link",
								fieldname: "customer",
								label: __("Customer"),
								options: "Customer",
								default: me.frm.doc.customer || undefined,
							},
						],
						get_query_method:
							"cut_to_pack_v2.cut_to_pack.doctype.multi_packing_list.multi_packing_list.multi_packing_list_query",
						get_query_filters: {
							docstatus: 1,
						},
					});
				},
				__("Get Items From")
			);
		}
	}
};

cur_frm.script_manager.make(erpnext.selling.CustomInvoiceController);
