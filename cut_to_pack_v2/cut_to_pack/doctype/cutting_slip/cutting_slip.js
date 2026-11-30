frappe.ui.form.on('Cutting Slip', {
    refresh:function(frm) {
        frm.set_query('dyed_subcontracting_receipt_no', function() {
            if (frm.doc.sale_order_no && frm.doc.project) {
                return {
                    filters: {
                        'project': frm.doc.project,
                        'sales_order': frm.doc.sale_order_no

                    }
                };
            }
        
        });
       
    frm.set_query('dyed_subcontracting_receipt_no', function() {
        return {
            filters: {
                'docstatus': 1
            }
        };
    });
    
    frm.set_query('dyed_fabric', 'fabric_costing_item', function () {
            return {
                filters: [["Item", "item_group", "=", "Fabric"]]
            };
        });

    frm.set_query("lot", "fabric_costing_item", function(doc, cdt, cdn) {
    let row = locals[cdt][cdn];
    return {
        filters: [["Batch", "item", "=", row.dyed_fabric]]
    };
    });

    },

// article:function(frm) {
//     if (!frm.doc.article) {
//         frm.clear_table("fabric_costing_item");
//         frm.refresh_field("fabric_costing_item");
//         return;
//     }
//     if (!frm.doc.sale_order && !frm.doc.color) {
//         frappe.msgprint(__("Please select a Sales Order and Color before selecting an Article."));
//         frm.set_value("article", ""); // Clear the article field
//         return;
//     }
//     frappe.call({
//         method: "cut_to_pack_v2.cut_to_pack.overrides.get_fabric_calculations.get_fabric_calculations",
//         args: {
//             article_no: frm.doc.article,
//             sales_order: frm.doc.sale_order_no,
//             color:frm.doc.color

//         },
//         callback(r) {
//             if (r.message && r.message.items && r.message.items.length > 0) {
//                 frm.clear_table("fabric_costing_item");
//                 frm.set_value("article_qty", r.message.qty);
//                 r.message.items.forEach(item => {
//                     let row = frm.add_child("fabric_costing_item");
//                     row.raw_fabric = item.item_code;
//                     row.gsm        = item.gsm;
//                     row.body_gross = item.body_gross;
//                     row.required_weight = frm.doc.article_qty * item.body_gross;
//                 });

               
//                 frm.refresh_field("fabric_costing_item");

//                 frappe.show_alert({
//                     message: __("Fabric Calculations fetched successfully."),
//                     indicator: "green"
//                 });
//             } else {
//                 frm.clear_table("fabric_costing_item");
//                 frm.refresh_field("fabric_costing_item");
//             }
//         }
//     });
// },
// color:function(frm) {
//     if (!frm.doc.article) {
//         frm.clear_table("fabric_costing_item");
//         frm.refresh_field("fabric_costing_item");
//         return;
//     }
//      if (!frm.doc.sale_order && !frm.doc.article) {
//         frappe.msgprint(__("Please select a Sales Order and Article before selecting an Color."));
//         frm.set_value("color", ""); // Clear the color field
//         return;
//     }

//     frappe.call({
//         method: "cut_to_pack_v2.cut_to_pack.overrides.get_fabric_calculations.get_fabric_calculations",
//         args: {
//             article_no: frm.doc.article,
//             sales_order: frm.doc.sale_order_no,
//             color:frm.doc.color
//         },
//         callback(r) {
//             if (r.message && r.message.items && r.message.items.length > 0) {
//                 frm.clear_table("fabric_costing_item");
//                 frm.set_value("article_qty", r.message.qty);
//                 r.message.items.forEach(item => {
//                     let row = frm.add_child("fabric_costing_item");
//                     row.raw_fabric = item.item_code;
//                     row.gsm        = item.gsm;
//                     row.body_gross = item.body_gross;
//                     row.required_weight = frm.doc.article_qty * item.body_gross;
//                 });

               
//                 frm.refresh_field("fabric_costing_item");

//                 frappe.show_alert({
//                     message: __("Fabric Calculations fetched successfully."),
//                     indicator: "green"
//                 });
//             } else {
//                 frm.clear_table("fabric_costing_item");
//                 frm.refresh_field("fabric_costing_item");
//             }
//         }
//     });
// },

    sales_order_no: function(frm) {
        // Trigger re-evaluation of the query when SO changes
        frm.set_query('article', function() {
            if (!frm.doc.sals_order_no) {
                return {}; // no filter if SO not selected
            }
            return {
                query: 'cut_to_pack_v2.cut_to_pack.overrides.get_items_from_sales_order.get_items_from_sales_order',
                filters: {
                    sales_order_no: frm.doc.sale_order_no
                }
            };
        });

        // Clear article if SO changes
        frm.set_value('article', '');
    },

    onload: function(frm) {
        // Also apply on load in case SO is already set
        frm.set_query('article', function() {
            if (!frm.doc.sale_order_no) {
                return {};
            }
            return {
                query: 'cut_to_pack_v2.cut_to_pack.overrides.get_items_from_sales_order.get_items_from_sales_order',
                filters: {
                    sales_order_no: frm.doc.sale_order_no
                }
            };
        });
    },
    dyed_subcontracting_receipt_no: function(frm) {
        const receipt_no = frm.doc.dyed_subcontracting_receipt_no;

        if (!receipt_no) {
            frm.clear_table("cutting_slip_item");
            frm.refresh_field("cutting_slip_item");
            return;
        }

        frappe.call({
            method: "cut_to_pack_v2.cut_to_pack.overrides.get_subcontracting_receipt_items.get_subcontracting_receipt_items",
            args: {
                subcontracting_receipt: receipt_no
            },
            callback: function(r) {
                if (!r.message || !r.message.length) {
                    frappe.msgprint(__("No items found for the selected Subcontracting Receipt."));
                    return;
                }

                frm.clear_table("cutting_slip_item");

                r.message.forEach(function(item) {
                    let row = frm.add_child("cutting_slip_item");
                    row.fabric_item  = item.item_code;
                    row.fabric_lot_no = item.batch_no;
                    row.supplier     = item.supplier;
                    row.qty          = item.qty;
                    row.dia          = item.custom_dia;
                    row.guage        = item.custom_guage;
                    row.color        = item.custom_color;
                });

                frm.refresh_field("cutting_slip_item");
                calculate_total_qty(frm);
            }
        });
    },
    cutting_wastage_percent:function(frm){
        calculate_total_qty(frm);
    }
});

frappe.ui.form.on("Cutting Slip Item", {
    gross_weight(frm, cdt, cdn) {
        calculate_total_qty(frm);
    },
    cutting_slip_item_remove(frm,cdt,cdn){
        calculate_total_qty(frm);
    }
});

function calculate_total_qty(frm) {
    let total_qty = 0;
    let total_gross_weight = 0;
    frm.doc.cutting_slip_item.forEach(function(row) {
        total_qty += row.qty || 0;
        total_gross_weight += row.gross_weight || 0;
    });
    frm.set_value('total_qty', total_qty);
    frm.set_value('total_gross_weight', total_gross_weight);

    const cutting_wastage_percent = frm.doc.cutting_wastage_percent || 0;
    const cutting_wastage_weight = total_qty * cutting_wastage_percent / 100;
    frm.set_value('cutting_wastage_weight', cutting_wastage_weight);

    const expected_cutting_pcs = total_gross_weight ? (total_qty - cutting_wastage_weight) / total_gross_weight : 0;
    frm.set_value('expected_cutting_pcs', expected_cutting_pcs);
}
