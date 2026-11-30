// Copyright (c) 2026, Safdar Ali and contributors
// For license information, please see license.txt

frappe.ui.form.on("Motif Purchase Order", {
	setup(frm) {
		frm.set_query("contact_person", () => {
			if (!frm.doc.supplier) {
				frappe.throw(__("Please select a Supplier first"));
			}
			return {
				query: "frappe.contacts.doctype.contact.contact.contact_query",
				filters: { link_doctype: "Supplier", link_name: frm.doc.supplier },
			};
		});

		frm.set_query("order_no", () => ({ filters: { docstatus: 1 } }));
	},

	onload(frm) {
		if (frm.is_new() && !frm.doc.company) {
			frm.set_value("company", frappe.defaults.get_user_default("Company"));
		}
	},

	supplier(frm) {
		frm.set_value("contact_person", null);
		if (!frm.doc.supplier) return;

		frappe.db
			.get_value("Supplier", frm.doc.supplier, ["supplier_primary_contact", "payment_terms"])
			.then(({ message }) => {
				if (!message) return;
				if (message.supplier_primary_contact) {
					frm.set_value("contact_person", message.supplier_primary_contact);
				}
				if (message.payment_terms && !frm.doc.payment_terms) {
					frm.set_value("payment_terms", message.payment_terms);
				}
			});
	},

	items_remove(frm) {
		calculate_totals(frm);
	},
});

frappe.ui.form.on("Motif Purchase Order Item", {
	cut_qty(frm, cdt, cdn) {
		calculate_totals(frm);
	},
	rate_per_pcs(frm, cdt, cdn) {
		calculate_totals(frm);
	},
	sales_tax_rate(frm, cdt, cdn) {
		calculate_totals(frm);
	},
});

// Mirror of MotifPurchaseOrder.calculate_totals in motif_purchase_order.py.
// The server recalculates on save, so it is the source of truth (incl. in_words).
function calculate_totals(frm) {
	let total_cut_qty = 0;
	let total_amount_ex_tax = 0;
	let total_sales_tax = 0;

	(frm.doc.items || []).forEach((row) => {
		row.amount = flt(flt(row.cut_qty) * flt(row.rate_per_pcs), precision("amount", row));
		row.sales_tax_amount = flt(
			(row.amount * flt(row.sales_tax_rate)) / 100,
			precision("sales_tax_amount", row)
		);
		row.amount_inc_tax = flt(row.amount + row.sales_tax_amount, precision("amount_inc_tax", row));

		total_cut_qty += flt(row.cut_qty);
		total_amount_ex_tax += row.amount;
		total_sales_tax += row.sales_tax_amount;
	});

	frm.doc.total_cut_qty = flt(total_cut_qty, precision("total_cut_qty"));
	frm.doc.total_amount_ex_tax = flt(total_amount_ex_tax, precision("total_amount_ex_tax"));
	frm.doc.total_sales_tax = flt(total_sales_tax, precision("total_sales_tax"));
	frm.doc.grand_total = flt(
		frm.doc.total_amount_ex_tax + frm.doc.total_sales_tax,
		precision("grand_total")
	);

	frm.refresh_field("items");
	frm.refresh_fields([
		"total_cut_qty",
		"total_amount_ex_tax",
		"total_sales_tax",
		"grand_total",
	]);
}
