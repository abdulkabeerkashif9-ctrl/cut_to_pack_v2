frappe.ui.form.on("Purchase Receipt", {
    refresh(frm) {
        frm.set_query("custom_lot_no", "items", function(frm, cdt, cdn) {
			let row = locals[cdt][cdn];
			return {
				filters: {
					"batch_qty": ["!=", 0],
					"item": row.custom_fabric_item,
                    "custom_color": row.custom_color
				}
			};
		})
        frm.set_query("lot_no", "custom_raw_material_consumption", function(frm, cdt, cdn) {
			let row = locals[cdt][cdn];
			return {
				filters: {
					"batch_qty": ["!=", 0],
					"item": row.yarn_item
				}
			};
		})

        

        // if(frm.doc.custom_request_for === "Dyeing Services") {
        //         frm.set_query("custom_greige_lot_no", "items", function(frm, cdt, cdn) {
        //         let row = locals[cdt][cdn];
        //         return {
        //             query: "cut_to_pack_v2.cut_to_pack.utils.custom_greige_lot_no_filter",
        //             filters: {
        //                 item: row.custom_fabric_item,
        //                 custom_color: row.custom_color,
        //                 warehouse: frm.doc.custom_supplier_warehouse
        //             }
        //         };
        //     });
        // } 

        if (frm.doc.docstatus === 1 && frm.doc.custom_request_for === "Knitting Services") {
            frm.add_custom_button(__("Knitting Entries"), () => {
                frappe.confirm(
                    __("This will create Stock Entries (Manufacture) for all matched finished items. Continue?"),
                    () => {
                        frappe.call({
                            method: "cut_to_pack_v2.cut_to_pack.overrides.trigger_knitting_stock_entries.trigger_knitting_stock_entries",
                            args: {
                                purchase_receipt: frm.doc.name
                            },
                            freeze: true,
                            freeze_message: __("Creating Stock Entries..."),
                            callback: (r) => {
                                if (!r.exc) {
                                    const { created, skipped } = r.message || {};
                                    if (created && created.length) {
                                        frappe.show_alert({
                                            message: __("Created {0} Stock Entr{1}: {2}", [
                                                created.length,
                                                created.length === 1 ? "y" : "ies",
                                                created.join(", ")
                                            ]),
                                            indicator: "green"
                                        });
                                    }
                                    if (skipped && skipped.length) {
                                        frappe.show_alert({
                                            message: __("Skipped rows (no raw material match): {0}", [skipped.join(", ")]),
                                            indicator: "orange"
                                        });
                                    }
                                }
                            }
                        });
                    }
                );
            });
        }

        if (frm.doc.docstatus === 1 && frm.doc.custom_request_for === "Dyeing Services") {
            frm.add_custom_button(__("Dyeing Entries"), () => {
                frappe.confirm(
                    __("This will create Stock Entries (Manufacture) for all dyed fabric rows. Continue?"),
                    () => {
                        frappe.call({
                            method: "cut_to_pack_v2.cut_to_pack.overrides.trigger_dyeing_stock_entries.trigger_dyeing_stock_entries",
                            args: {
                                purchase_receipt: frm.doc.name
                            },
                            freeze: true,
                            freeze_message: __("Creating Stock Entries..."),
                            callback: (r) => {
                                if (!r.exc) {
                                    const { created } = r.message || {};
                                    if (created && created.length) {
                                        frappe.show_alert({
                                            message: __("Created {0} Stock Entr{1}: {2}", [
                                                created.length,
                                                created.length === 1 ? "y" : "ies",
                                                created.join(", ")
                                            ]),
                                            indicator: "green"
                                        });
                                    }
                                }
                            }
                        });
                    }
                );
            });
        }
    }
});

frappe.ui.form.on("Purchase Receipt Item", {
    custom_dyeing_wastage_(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if (row.custom_dyeing_wastage_>0) {
            var custom_dyeing_wastage_qty = flt(row.custom_dyeing_wastage_/100 * row.qty, 2);
            frappe.model.set_value(cdt, cdn, "custom_dyeing_wastage_qty", custom_dyeing_wastage_qty);
        }else{
            frappe.model.set_value(cdt, cdn, "custom_dyeing_wastage_qty", 0);
        }
    },
    qty: function(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        if (row.custom_dyeing_wastage_>0) {
            var custom_dyeing_wastage_qty = flt(row.custom_dyeing_wastage_/100 * row.qty, 2);
            frappe.model.set_value(cdt, cdn, "custom_dyeing_wastage_qty", custom_dyeing_wastage_qty);
        }else{
            frappe.model.set_value(cdt, cdn, "custom_dyeing_wastage_qty", 0);
        }
    }
}); 