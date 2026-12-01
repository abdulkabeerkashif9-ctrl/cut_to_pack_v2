// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt
frappe.ui.form.on("Yarn Issue Entry", {
	refresh(frm) {
		frm.set_query("lot_no", "yarn_issue_entry_item", function(doc, cdt, cdn) {
			let row = locals[cdt][cdn];
			return {
				filters: {
					"batch_qty": ["!=", 0],
					"item": row.fabric_item,
					"custom_color": row.color,
				}
			};
		});
	},
	onload(frm) {
		if (frm.is_new() && frm.doc.purchase_order_no) {
			frappe.call({
				method: "cut_to_pack_v2.cut_to_pack.doctype.yarn_issue_entry.yarn_issue_entry.get_details_from_purchase_order",
				args: { purchase_order: frm.doc.purchase_order_no },
				freeze: true,
				freeze_message: __("Fetching details from Purchase Order..."),
				callback(r) {
					if (r.exc || !r.message) return;
					const data = r.message;
					console.log(data);
					frm.set_value("date", data.date);
					frm.set_value("supplier", data.supplier);
					frm.set_value("supplier_warehouse", data.supplier_warehouse);
					frm.set_value("sales_order", data.sales_order);
					frm.set_value("customer", data.customer);
					frm.set_value("article", data.article);
					frm.set_value("style", data.style);
					
					frm.clear_table("yarn_issue_entry_item");
					(data.items || []).forEach((item) => {
						const row = frm.add_child("yarn_issue_entry_item");
						row.fabric_item = item.service_item;
						row.color = item.color;
						row.article = item.article;
						row.service_item = "";
						row.dyed_fabric = item.dyed_fabric;
						row.qty = item.qty;

					});
					frm.refresh_field("yarn_issue_entry_item");
				}
			});
		}
	}
});

frappe.ui.form.on("Yarn Issue Entry Item", {
	qty(frm, cdt, cdn) {
		validate_issued_qty(frm, cdt, cdn);
	}
});

function calculate_dyed_fabric_qty(cdt, cdn) {
	const row = locals[cdt][cdn];
	const qty = flt(row.qty);
	const wastage = flt(row.dyeing_wastage_percentage);
	frappe.model.set_value(cdt, cdn, "dyed_fabric_qty", qty - (qty * wastage / 100));
}

function validate_issued_qty(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!frm.doc.purchase_order_no || !row.fabric_item) return;

	frappe.call({
		method: "cut_to_pack_v2.cut_to_pack.doctype.yarn_issue_entry.yarn_issue_entry.get_available_qty",
		args: {
			purchase_order: frm.doc.purchase_order_no,
			fabric_item: row.fabric_item,
			color: row.color,
			article: row.article || ""
		},
		callback(r) {
			let available_qty = flt(r.message);

			// account for OTHER rows in this same document against the same
			// yarn item + color — exclude the row being validated itself
			(frm.doc.yarn_issue_entry_item || []).forEach((d) => {
				if (
					d.name !== cdn &&
					d.fabric_item === row.fabric_item &&
					d.color === row.color &&
					(d.article || "") === (row.article || "")
				) {
					available_qty -= flt(d.qty);
				}
			});

			available_qty = Math.max(available_qty, 0);

			if (flt(row.qty) > available_qty) {
				frappe.msgprint(
					__("Available qty for yarn item {0} against Purchase Order {1} is only {2}. Qty has been reset to the available quantity.",
						[row.fabric_item, frm.doc.purchase_order_no, available_qty])
				);
				frappe.model.set_value(cdt, cdn, "qty", available_qty);
			}
		}
	});
}