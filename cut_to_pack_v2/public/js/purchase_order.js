frappe.ui.form.on("Purchase Order", {
    refresh(frm) {
        
        // configure_child_columns(frm);

        if (frm.doc.custom_request_for === "Dyeing Services") {
            frm.add_custom_button(__("Fabric Issue Entry"), () => {
                frappe.new_doc("Fabric Issue Entry", {
                    purchase_order_no: frm.doc.name
                });
            });
        }

        if (frm.doc.custom_request_for === "Yarn Dyeing") {
            frm.add_custom_button(__("Yarn Issue Entry"), () => {
                frappe.new_doc("Yarn Issue Entry", {
                    purchase_order_no: frm.doc.name
                });
            });
        }
            
        // for Fabric Material Request
        if (
            frm.doc.docstatus === 0 &&
            frm.doc.supplier
        ) {

            frm.add_custom_button(
                __("Yarn Dyeing Material Request"),
                () => {
                    erpnext.buying.fabric_material_request.make(frm);
                }
                
            );

        }
    },
    //  onload_post_render(frm) {
    //     configure_child_columns(frm);
    // },
    // custom_request_for(frm) {
    //     configure_child_columns(frm);
    // }
})

frappe.ui.form.on("Purchase Order Item", {
    custom_bags: function(frm, cdt, cdn) {
        var d = locals[cdt][cdn];
        if(d.custom_item_group == "Yarn"){
        let bags = d.custom_bags || 0;
        let qty = flt(bags) * 100;
        frappe.model.set_value(cdt, cdn, "qty", qty);
        } else{
            frappe.model.set_value(cdt, cdn, "custom_bags", 0);
            frappe.model.set_value(cdt, cdn, "qty", 1);
        }
       
    },
    item_code: function(frm, cdt, cdn) {
        var d = locals[cdt][cdn];
        if(d.custom_item_group == "Yarn"){
        let bags = d.custom_bags || 0;
        let qty = flt(bags) * 100;
        frappe.model.set_value(cdt, cdn, "qty", qty);
        } else{
            frappe.model.set_value(cdt, cdn, "custom_bags", 0);
            frappe.model.set_value(cdt, cdn, "qty", 1);
        }
       
    }
});

// for Fabric Material Request

erpnext.buying.fabric_material_request = {

    make: function (frm) {

        let d = new frappe.ui.form.MultiSelectDialog({

            doctype: "Material Request",

            target: frm,

            setters: {
                company: frm.doc.company,
                schedule_date: undefined,
            },

            add_filters_group: 1,

            date_field: "transaction_date",

            get_query() {
                return {
                    filters: {
                        docstatus: 1,
                        material_request_type: "Purchase",
                        status: ["!=", "Stopped"],
                        per_ordered: ["<", 100],
                        custom_request_for: "Yarn Dyeing",
                    }
                };
            },

            action(selections) {

                if (!selections.length) {
                    return;
                }

                // Hide the dialog
                d.dialog.hide();

                frappe.call({
                    method: "cut_to_pack_v2.cut_to_pack.overrides.get_fabric_item_from_material_request.get_fabric_item_from_material_request",
                    args: {
                        source_names: selections,
                        target_doc: frm.doc
                    },
                    freeze: true,
                    callback: function (r) {

                        if (!r.exc) {

                            frm.clear_table("items");

                            (r.message.items || []).forEach(function(row) {
                                frm.add_child("items", row);
                            });

                            frm.refresh_field("items");
                        }
                    }
                });
            }
        });

    }

};





// ─── Column config per custom_request_for value ────────────────────────
// Add a fieldname to a list = shown for that mode. Anything not listed
// for the active mode is hidden automatically.
// "columns" is the width out of 10 — total across ALL visible columns
// must stay <= 10 or Frappe silently drops the extras.

const COLUMN_CONFIG = {
    "Knitting Services": {
        show: [
            { fieldname: "custom_style",       columns: 2 },
            // { fieldname: "custom_gauge",       columns: 1 },
            // { fieldname: "custom_yarn_count",  columns: 1 },
            // { fieldname: "custom_machine_dia", columns: 1 },
        ]
    },
    "Dyeing Services": {
        show: [
            // { fieldname: "custom_color",       columns: 2 },
            // { fieldname: "custom_shade_no",    columns: 1 },
            // { fieldname: "custom_gsm",         columns: 1 },
            // { fieldname: "custom_finish_type", columns: 1 },
        ]
    },
    // "Weaving Services": {
    //     show: [
    //         { fieldname: "custom_warp_count", columns: 1 },
    //         { fieldname: "custom_weft_count", columns: 1 },
    //         { fieldname: "custom_reed_pick",  columns: 1 },
    //     ]
    // },

    // Fallback when custom_request_for is empty or unrecognised
    "__default__": {
        show: []
    }
};

// Fields whose width should shrink when extra columns appear,
// to stay under the 10-unit budget. Optional.
const BASE_COLUMNS = {
    // item_code: { normal: 3, compact: 2 },
    // description: { normal: 3, compact: 2 },
};


// function configure_child_columns(frm) {
//     const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
//     if (!grid) return;

//     const mode = frm.doc.custom_request_for;
//     const config = COLUMN_CONFIG[mode] || COLUMN_CONFIG["__default__"];

//     // Every field mentioned anywhere in the config
//     const all_fields = new Set();
//     Object.values(COLUMN_CONFIG).forEach(cfg =>
//         cfg.show.forEach(f => all_fields.add(f.fieldname))
//     );

//     // 1. Hide everything managed by this script
//     all_fields.forEach(fieldname => {
//         grid.toggle_display(fieldname, false);
//         grid.update_docfield_property(fieldname, "columns", 0);
//     });

//     // 2. Show only what the active mode asks for
//     config.show.forEach(f => {
//         grid.toggle_display(f.fieldname, true);
//         grid.update_docfield_property(f.fieldname, "columns", f.columns || 1);
//     });

//     // 3. Shrink base columns if we added any extras
//     const compact = config.show.length > 0;
//     Object.keys(BASE_COLUMNS).forEach(fieldname => {
//         const w = BASE_COLUMNS[fieldname];
//         grid.update_docfield_property(
//             fieldname, "columns", compact ? w.compact : w.normal
//         );
//     });

//     // 4. Rebuild layout
//     grid.visible_columns = null;
//     grid.setup_visible_columns();
//     grid.refresh();
// }