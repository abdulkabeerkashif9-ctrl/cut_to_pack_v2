// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt

frappe.ui.form.on("Packing List", {
	refresh(frm) {
		frm.set_query("sales_order", function () {
			return {
				filters: {
					docstatus: 1,
					status: ["not in", ["Closed", "Completed"]],
					company: frm.doc.company
				}
			};
		});
	},
	sales_order(frm) {
		if (!frm.doc.sales_order) {
			frm.clear_table("packing_detail");
			frm.refresh_field("packing_detail");
			calculate_totals(frm);
			return;
		}

		frappe.call({
			method: "cut_to_pack_v2.cut_to_pack.doctype.packing_list.packing_list.get_items_from_sales_order",
			args: { sales_order: frm.doc.sales_order },
			freeze: true,
			freeze_message: __("Fetching items from Sales Order..."),
			callback(r) {
				if (r.exc) return;

				frm.clear_table("packing_detail");
				(r.message || []).forEach((item) => {
					const row = frm.add_child("packing_detail");
					Object.assign(row, item);
				});
				frm.refresh_field("packing_detail");
				calculate_totals(frm);
			}
		});
	}
});

frappe.ui.form.on("Packing Detail", {
	pcs_per_ctn(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	no_of_ctn(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	loose_ctn(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	loose_pcs(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	weight_per_pcs(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	weight_per_ctn(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	length_cm(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	width_cm(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	height_cm(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	packing_detail_add(frm) {
		calculate_totals(frm);
	},
	packing_detail_remove(frm) {
		calculate_totals(frm);
	}
});

function calculate_row(frm, cdt, cdn) {
	const row = locals[cdt][cdn];

	const pack_qty = flt(row.pcs_per_ctn) * (flt(row.no_of_ctn) + flt(row.loose_ctn)) + flt(row.loose_pcs);
	frappe.model.set_value(cdt, cdn, "pack_qty", pack_qty);

	const short_excess_percentage = flt(row.qty) ? (pack_qty / flt(row.qty)) * 100 : 0;
	frappe.model.set_value(cdt, cdn, "short_excess_percentage", short_excess_percentage);

	const total_ctn = flt(row.no_of_ctn) + flt(row.loose_ctn);
	frappe.model.set_value(cdt, cdn, "total_ctn", total_ctn);

	const net_weight = flt(row.weight_per_pcs) * pack_qty;
	frappe.model.set_value(cdt, cdn, "net_weight", net_weight);

	const ctn_weight = (flt(row.no_of_ctn) + flt(row.loose_ctn)) * flt(row.weight_per_ctn);
	frappe.model.set_value(cdt, cdn, "ctn_weight", ctn_weight);

	frappe.model.set_value(cdt, cdn, "gross_weight", net_weight + ctn_weight);

	const cbm = (flt(row.length_cm) * flt(row.width_cm) * flt(row.height_cm)) / 1000000;
	frappe.model.set_value(cdt, cdn, "cbm", cbm);

	calculate_totals(frm);
}

function calculate_totals(frm) {
	let total_ctn = 0;
	let total_pack_qty = 0;
	let total_cbm = 0;

	(frm.doc.packing_detail || []).forEach((row) => {
		total_ctn += flt(row.total_ctn);
		total_pack_qty += flt(row.pack_qty);
		total_cbm += flt(row.cbm);
	});

	frm.set_value("total_ctn", total_ctn);
	frm.set_value("total_pack_qty", total_pack_qty);
	frm.set_value("total_cbm", total_cbm);

	calculate_carton_marking(frm);
}

function calculate_carton_marking(frm) {
	let carton_counter = 0;

	(frm.doc.packing_detail || []).forEach((row) => {
		const no_of_ctn = cint(row.no_of_ctn);
		let carton_no_marking = "";

		if (no_of_ctn > 0) {
			const start = carton_counter + 1;
			const end = carton_counter + no_of_ctn;
			carton_no_marking = start === end ? `${start}` : `${start}-${end}`;
			carton_counter = end;
		}

		frappe.model.set_value(row.doctype, row.name, "carton_no_marking", carton_no_marking);
	});
}
