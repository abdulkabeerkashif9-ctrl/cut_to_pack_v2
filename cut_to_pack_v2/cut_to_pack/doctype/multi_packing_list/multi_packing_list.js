// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt

frappe.ui.form.on("Multi Packing List", {
	refresh(frm) {
		frm.set_query("prepack", "packing_detail", () => {
			return { filters: { packing: 1 } };
		});
	},
	sales_orders_remove(frm) {
		sync_items(frm);
	}
});

frappe.ui.form.on("Multi Packing List Sales Order", {
	sales_order(frm) {
		sync_items(frm);
	}
});

frappe.ui.form.on("Multi Packing Detail", {
	pcs_per_ctn(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	no_of_ctn(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	prepack(frm, cdt, cdn) {
		calculate_row(frm, cdt, cdn);
	},
	loose_ctn(frm, cdt, cdn) {
		calculate_totals(frm);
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
	gross_weight_per_ctn(frm, cdt, cdn) {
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

function sync_items(frm) {
	// Diff the header's Sales Orders against what's already in Packing Detail
	// (each row carries its own sales_order) so existing rows - and any manual
	// edits on them - are left untouched. Only newly-added orders are fetched
	// and appended; only removed orders have their rows taken out.
	const current_sales_orders = (frm.doc.sales_orders || [])
		.map((row) => row.sales_order)
		.filter((so) => so);

	const sales_orders_in_detail = new Set(
		(frm.doc.packing_detail || []).map((row) => row.sales_order).filter((so) => so)
	);

	const to_add = current_sales_orders.filter((so) => !sales_orders_in_detail.has(so));
	const to_remove = [...sales_orders_in_detail].filter((so) => !current_sales_orders.includes(so));

	if (to_remove.length) {
		remove_items_for_sales_orders(frm, to_remove);
	}

	if (to_add.length) {
		append_items_for_sales_orders(frm, to_add);
	} else {
		calculate_totals(frm);
	}
}

function remove_items_for_sales_orders(frm, sales_orders_to_remove) {
	frm.doc.packing_detail = (frm.doc.packing_detail || []).filter(
		(row) => !sales_orders_to_remove.includes(row.sales_order)
	);
	frm.refresh_field("packing_detail");
}

function append_items_for_sales_orders(frm, sales_orders_to_add) {
	frappe.call({
		method: "cut_to_pack_v2.cut_to_pack.doctype.multi_packing_list.multi_packing_list.get_items_from_sales_orders",
		args: { sales_orders: sales_orders_to_add },
		freeze: true,
		freeze_message: __("Fetching items from Sales Orders..."),
		callback(r) {
			if (r.exc) return;

			(r.message || []).forEach((item) => {
				const row = frm.add_child("packing_detail");
				Object.assign(row, item);
			});
			frm.refresh_field("packing_detail");
			calculate_totals(frm);
		}
	});
}

function calculate_row(frm, cdt, cdn) {
	const row = locals[cdt][cdn];

	if (row.prepack) {
		// Prepack rows share one no_of_ctn entered on a single row of the group;
		// pack_qty for every row in the group is that shared no_of_ctn x each
		// row's own packing_average, instead of the pcs_per_ctn based formula.
		apply_prepack_group_pack_qty(frm, row.prepack);
	} else {
		set_pack_qty(frm, cdt, cdn);
		calculate_dependent_fields(frm, cdt, cdn);
	}

	calculate_totals(frm);
}

function set_pack_qty(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const pack_qty = flt(row.pcs_per_ctn) * (flt(row.no_of_ctn) + flt(row.loose_ctn)) + flt(row.loose_pcs);
	frappe.model.set_value(cdt, cdn, "pack_qty", pack_qty);
}

function apply_prepack_group_pack_qty(frm, prepack) {
	const group_rows = (frm.doc.packing_detail || []).filter((r) => r.prepack === prepack);
	const source_row = group_rows.find((r) => flt(r.no_of_ctn));
	const no_of_ctn_value = flt(source_row ? source_row.no_of_ctn : 0);

	group_rows.forEach((r) => {
		const pack_qty = no_of_ctn_value * flt(r.packing_average);
		frappe.model.set_value(r.doctype, r.name, "pack_qty", pack_qty);
		calculate_dependent_fields(frm, r.doctype, r.name);
	});
}

function calculate_dependent_fields(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const pack_qty = flt(row.pack_qty);

	const short_excess_percentage = flt(row.qty) ? (pack_qty / flt(row.qty)) * 100 : 0;
	frappe.model.set_value(cdt, cdn, "short_excess_percentage", short_excess_percentage);

	const total_ctn = flt(row.no_of_ctn) + flt(row.loose_ctn);
	frappe.model.set_value(cdt, cdn, "total_ctn", total_ctn);

	const net_weight_total_ctn = flt(row.no_of_ctn) * flt(row.weight_per_ctn);
	frappe.model.set_value(cdt, cdn, "net_weight_total_ctn", net_weight_total_ctn);

	const gross_weight_total_ctn = flt(row.no_of_ctn) * flt(row.gross_weight_per_ctn);
	frappe.model.set_value(cdt, cdn, "gross_weight_total_ctn", gross_weight_total_ctn);

	const net_weight = flt(row.weight_per_pcs) * pack_qty;
	frappe.model.set_value(cdt, cdn, "net_weight", net_weight);

	const ctn_weight = (flt(row.no_of_ctn) + flt(row.loose_ctn)) * flt(row.weight_per_ctn);
	frappe.model.set_value(cdt, cdn, "ctn_weight", ctn_weight);

	frappe.model.set_value(cdt, cdn, "gross_weight", net_weight + ctn_weight);

	const cbm = (flt(row.length_cm) * flt(row.width_cm) * flt(row.height_cm)) / 1000000;
	frappe.model.set_value(cdt, cdn, "cbm", cbm);
}

function calculate_totals(frm) {
	let total_ctn = 0;
	let total_pack_qty = 0;
	let total_cbm = 0;
	let total_net_weight = 0;
	let total_gross_weight = 0;

	(frm.doc.packing_detail || []).forEach((row) => {
		total_ctn += flt(row.no_of_ctn) + flt(row.loose_ctn);
		total_pack_qty += flt(row.pack_qty);
		total_cbm += flt(row.cbm);
		total_net_weight += flt(row.net_weight_total_ctn);
		total_gross_weight += flt(row.gross_weight_total_ctn);
	});

	frm.set_value("total_ctn", total_ctn);
	frm.set_value("total_pack_qty", total_pack_qty);
	frm.set_value("total_cbm", total_cbm);
	frm.set_value("total_net_weight", total_net_weight);
	frm.set_value("total_gross_weight", total_gross_weight);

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
