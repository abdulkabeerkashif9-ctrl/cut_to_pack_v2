frappe.ui.form.on('Sales Order', {

refresh(frm) {
    frm.set_query("custom_article_no", function() {
    return {
        filters: [
            ["item_group", "=", "Products"]
        ]
    };
    });

    // ── Select Articles (multi-article order lines) ─────────────────────
    if (frm.doc.docstatus === 0) {
        frm.add_custom_button(__('Select Articles'), function() {
            open_select_articles_dialog(frm);
        });
    }


    // ── Material Requests group ──────────────────────────────────────────
    if (parseInt(frm.doc.custom_procure_ready_fabric) === 0) {
    frm.add_custom_button(__('Yarn'), function() {
        create_material_request_for_fabric(frm);
    }, __('Material Request'));

     frm.add_custom_button(__('Knitting Service'), function() {
        create_material_request_for_knitting_service(frm);
    }, __('Material Request'));
    }else{
       frm.remove_custom_button(__('Yarn'), __('Material Request'));
       frm.remove_custom_button(__('Knitting Service'), __('Material Request'));
    }

  

    frm.add_custom_button(__('Accessories'), function() {
        create_material_request_for_accessories(frm);
    }, __('Material Request'));

     frm.add_custom_button(__('Other Accessories'), function() {
        create_material_request_for_other_accessories(frm);
    }, __('Material Request'));



     frm.add_custom_button(__('Ready Fabric'), function() {
        create_material_request_for_ready_fabric(frm);
    }, __('Material Request'));

    frm.add_custom_button(__('Dyeing Service'), function() {
        create_material_request_for_dyeing_service(frm);
    }, __('Material Request'));

    frm.add_custom_button(__('Yarn Dyeing'), function() {
        create_material_request_for_yarn_dyeing(frm);
    }, __('Material Request'));

    frm.add_custom_button(__('Printing Service'), function() {
        create_material_request_for_printing_service(frm);
    }, __('Material Request'));
    // Style the group button itself
    // frm.page.btn_primary.hide(); // optional: hide if not needed
    setTimeout(() => {
        // frm.custom_buttons is keyed by item label, so look the group up on the page
        const group_btn = frm.page.get_inner_group_button(__('Material Request')).find('> button');
        if (group_btn.length && !group_btn.find('i.fa-cubes').length) {
            group_btn.css({ 'background-color': '#056936', 'color': 'white' });
            group_btn.prepend('<i class="fa fa-cubes" style="margin-right: 5px;"></i>');
        }
        add_material_request_menu_icons(frm);
    }, 0);

    
},
 custom_procure_ready_fabric(frm) {
        frm.refresh();
    }
});

// Icon for each item in the "Material Request" dropdown.
// Small line icons drawn for each material, in the same style as the
// erpnext_theme app's menu icons (16px, thin stroke, muted colour, .bt-pm-icon span).
// The theme gives anything starting with "Print" its own icon, so each item is
// marked done to stop it adding a second one to "Printing Service".
const MR_ICON_PATHS = {
    // ball of yarn with a loose thread
    'Yarn': `
        <circle cx="11" cy="10" r="8"/>
        <path d="M4.5 6.5c4 0 9 2.5 12.5 7.5"/>
        <path d="M3.5 11c3.5 0 7.5 2 10 6.5"/>
        <path d="M8 2.5c3.5 2 6.5 6 7.5 11"/>
        <path d="M11 18c2.5 2.5 5 3 7 2s2.5-2.5 4-2"/>`,
    // two knitting needles crossing, with a row of stitches
    'Knitting Service': `
        <path d="M4 20 16 4"/><circle cx="16.5" cy="3.5" r="1"/>
        <path d="M20 20 8 4"/><circle cx="7.5" cy="3.5" r="1"/>
        <path d="M5 16l2 2.5 2-2.5 2 2.5 2-2.5 2 2.5 2-2.5 2 2.5"/>`,
    // sewing button
    'Accessories': `
        <circle cx="12" cy="12" r="9"/>
        <circle cx="12" cy="12" r="5.5"/>
        <circle cx="10.5" cy="10.5" r="0.6"/><circle cx="13.5" cy="10.5" r="0.6"/>
        <circle cx="10.5" cy="13.5" r="0.6"/><circle cx="13.5" cy="13.5" r="0.6"/>`,
    // zipper
    'Other Accessories': `
        <path d="M12 2v14"/>
        <path d="M9 4h2M13 6h2M9 8h2M13 10h2M9 12h2M13 14h2"/>
        <rect x="9.5" y="16" width="5" height="3" rx="1"/>
        <path d="M12 19v3"/>`,
    // roll of fabric with a sheet unrolled
    'Ready Fabric': `
        <ellipse cx="6" cy="7" rx="3" ry="4"/>
        <circle cx="6" cy="7" r="1"/>
        <path d="M6 3h12c1.7 0 3 1.8 3 4s-1.3 4-3 4"/>
        <path d="M9 7v13h12V7"/>
        <path d="M12 11v6M15 11v6M18 11v6"/>`,
    // dye drop
    'Dyeing Service': `
        <path d="M12 2.5s-6.5 7.3-6.5 12a6.5 6.5 0 0 0 13 0c0-4.7-6.5-12-6.5-12z"/>
        <path d="M9 15a3 3 0 0 0 3 3"/>`,
    // small ball of yarn with a dye drop above
    'Yarn Dyeing': `
        <circle cx="10" cy="15" r="6"/>
        <path d="M5 13c3 0 6 1.5 8.5 5"/>
        <path d="M7 9.8c2.5 1.2 4.5 4 5 7.7"/>
        <path d="M18.5 2s-3 3.3-3 5.5a3 3 0 0 0 6 0c0-2.2-3-5.5-3-5.5z"/>`,
    // colour spray can: nozzle on top, spray of dots coming out
    'Printing Service': `
        <rect x="4" y="10" width="9" height="12" rx="1.5"/>
        <path d="M5.5 10V8.5A1.5 1.5 0 0 1 7 7h3a1.5 1.5 0 0 1 1.5 1.5V10"/>
        <rect x="7" y="4" width="3" height="3" rx="0.5"/>
        <path d="M10 5.5h1.5"/>
        <path d="M4 14h9"/>
        <path d="M14.5 5.5h.01M17 3.5h.01M17 5.5h.01M17 7.5h.01M19.5 2h.01M19.5 4.5h.01M19.5 6.5h.01M19.5 9h.01M22 3.5h.01M22 6h.01M22 8.5h.01"/>`,
};

function mr_menu_icon_svg(label) {
    return `<svg class="icon icon-sm" viewBox="0 0 24 24" width="16" height="16" fill="none"
        stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"
        aria-hidden="true">${MR_ICON_PATHS[label]}</svg>`;
}

function add_material_request_menu_icons(frm) {
    Object.keys(MR_ICON_PATHS).forEach(label => {
        const $item = frm.custom_buttons[__(label)];   // the dropdown <a> item
        if (!$item || !$item.length) return;

        $item.find('.bt-pm-icon, .menu-item-icon').remove();   // drop the theme's icon, if any
        $item.prepend(`<span class="bt-pm-icon">${mr_menu_icon_svg(label)}</span>`);
        $item.attr('data-bt-page-icon-done', '1');           // tell the theme to skip it
    });
}

frappe.ui.form.on("Sales Order Item", {

    qty(frm, cdt, cdn) {
        calculate_b_qty(frm, cdt, cdn);
    },

    custom_b_qty_percent(frm, cdt, cdn) {
        calculate_b_qty(frm, cdt, cdn);
    },

});

function calculate_b_qty(frm, cdt, cdn) {
    const row = locals[cdt][cdn];

    const qty     = flt(row.qty);
    const percent = flt(row.custom_b_qty_percent);

    const b_qty  = flt((qty * percent) / 100, precision("custom_b_qty", row));
    const ab_qty = flt(qty + b_qty, precision("custom_ab_qty", row));

    frappe.model.set_value(cdt, cdn, "custom_b_qty",  b_qty);
    frappe.model.set_value(cdt, cdn, "custom_ab_qty", ab_qty);
}

function create_material_request_for_knitting_service(frm){
    let dialog = new frappe.ui.Dialog({
                title: __('Create Service Material Request'),
                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "schedule_date",
                        label: __("Required By Date"),
                        reqd: 1,
                        default: frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
                    }
                ],
                primary_action_label: __("Create"),
                primary_action(values) {
                    dialog.hide();
                    frappe.call({
                        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_knitting_service.create_material_request_for_knitting_service",
                        args: {
                            sales_order    : frm.doc.name,
                            schedule_date  : values.schedule_date
                        },
                        freeze: true,
                        freeze_message: __("Creating Material Request..."),
                        callback(r) {
                            if (r.message) {
                                frappe.set_route("Form", r.message.doctype, r.message.name);
                            }
                        }
                    });
                }
            });
            dialog.show();
}

function create_material_request_for_ready_fabric(frm){
    let dialog = new frappe.ui.Dialog({
                title: __('Create Ready Fabric Material Request'),
                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "schedule_date",
                        label: __("Required By Date"),
                        reqd: 1,
                        default: frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
                    }
                ],
                primary_action_label: __("Create"),
                primary_action(values) {
                    dialog.hide();
                    frappe.call({
                        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_ready_fabric.create_material_request_for_ready_fabric",
                        args: {
                            sales_order    : frm.doc.name,
                            schedule_date  : values.schedule_date
                        },
                        freeze: true,
                        freeze_message: __("Creating Material Request..."),
                        callback(r) {
                            if (r.message) {
                                frappe.set_route("Form", r.message.doctype, r.message.name);
                            }
                        }
                    });
                }
            });
            dialog.show();
}


function create_material_request_for_dyeing_service(frm){
    let dialog = new frappe.ui.Dialog({
                title: __('Create Service Material Request'),
                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "schedule_date",
                        label: __("Required By Date"),
                        reqd: 1,
                        default: frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
                    }
                ],
                primary_action_label: __("Create"),
                primary_action(values) {
                    dialog.hide();
                    frappe.call({
                        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_dyeing_service.create_material_request_for_dyeing_service",
                        args: {
                            sales_order    : frm.doc.name,
                            schedule_date  : values.schedule_date
                        },
                        freeze: true,
                        freeze_message: __("Creating Material Request..."),
                        callback(r) {
                            if (r.message) {
                                frappe.set_route("Form", r.message.doctype, r.message.name);
                            }
                        }
                    });
                }
            });
            dialog.show();
}

function create_material_request_for_printing_service(frm){
    let dialog = new frappe.ui.Dialog({
                title: __('Create Service Material Request'),
                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "schedule_date",
                        label: __("Required By Date"),
                        reqd: 1,
                        default: frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
                    }
                ],
                primary_action_label: __("Create"),
                primary_action(values) {
                    dialog.hide();
                    frappe.call({
                        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_printing_service.create_material_request_for_printing_service",
                        args: {
                            sales_order    : frm.doc.name,
                            schedule_date  : values.schedule_date
                        },
                        freeze: true,
                        freeze_message: __("Creating Material Request..."),
                        callback(r) {
                            if (r.message) {
                                frappe.set_route("Form", r.message.doctype, r.message.name);
                            }
                        }
                    });
                }
            });
            dialog.show();
}

function create_material_request_for_fabric(frm){
    let dialog = new frappe.ui.Dialog({
                title: __('Create Fabric Material Request'),
                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "schedule_date",
                        label: __("Required By Date"),
                        reqd: 1,
                        default: frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
                    }
                ],
                primary_action_label: __("Create"),
                primary_action(values) {
                    dialog.hide();
                    frappe.call({
                        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_fabric.create_material_request_for_fabric",
                        args: {
                            sales_order    : frm.doc.name,
                            schedule_date  : values.schedule_date
                        },
                        freeze: true,
                        freeze_message: __("Creating Material Request..."),
                        callback(r) {
                            if (r.message) {
                                frappe.set_route("Form", r.message.doctype, r.message.name);
                            }
                        }
                    });
                }
            });
            dialog.show();
}


function create_material_request_for_yarn_dyeing(frm){
    let dialog = new frappe.ui.Dialog({
                title: __('Create Yarn Dyeing Material Request'),
                fields: [
                    {
                        fieldtype: "Date",
                        fieldname: "schedule_date",
                        label: __("Required By Date"),
                        reqd: 1,
                        default: frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
                    }
                ],
                primary_action_label: __("Create"),
                primary_action(values) {
                    dialog.hide();
                    frappe.call({
                        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_yarn_dyeing.create_material_request_for_yarn_dyeing",
                        args: {
                            sales_order    : frm.doc.name,
                            schedule_date  : values.schedule_date
                        },
                        freeze: true,
                        freeze_message: __("Creating Material Request..."),
                        callback(r) {
                            if (r.message) {
                                frappe.set_route("Form", r.message.doctype, r.message.name);
                            }
                        }
                    });
                }
            });
            dialog.show();
}
// ============================================================
// Frappe Client Script — Sales Order
// DocType: Sales Order
// Purpose: Create Material Request for Fabric from Cost Sheet
// ============================================================

// ─────────────────────────────────────────────────────────────
// Ask user for schedule_date then create the MR
// ─────────────────────────────────────────────────────────────
function create_material_request_for_accessories(frm) {
    const dialog = new frappe.ui.Dialog({
        title:  __("Create Material Request (Accessories)"),
        fields: [
            {
                fieldtype:  "Date",
                fieldname:  "schedule_date",
                label:      __("Schedule Date"),
                reqd:       1,
                default:    frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
            }
        ],
        primary_action_label: __("Create"),
        primary_action(values) {
            dialog.hide();
            call_create_accessories_mr(frm, values.schedule_date);
        }
    });

    dialog.show();
}

function create_material_request_for_other_accessories(frm) {
    const dialog = new frappe.ui.Dialog({
        title:  __("Create Material Request (Other Accessories)"),
        fields: [
            {
                fieldtype:  "Date",
                fieldname:  "schedule_date",
                label:      __("Schedule Date"),
                reqd:       1,
                default:    frappe.datetime.add_days(frappe.datetime.nowdate(), 7)
            }
        ],
        primary_action_label: __("Create"),
        primary_action(values) {
            dialog.hide();
            call_create_other_accessories_mr(frm, values.schedule_date);
        }
    });

    dialog.show();
}
// ─────────────────────────────────────────────────────────────
// Call whitelisted Python function
// ─────────────────────────────────────────────────────────────
function call_create_accessories_mr(frm, schedule_date) {
    frappe.dom.freeze(__("Creating Material Request..."));

    frappe.call({
        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_accessories.create_material_request_for_accessories",
        // ↑ Replace "your_app" with your actual app name
        args: {
            sales_order:   frm.doc.name,
            schedule_date: schedule_date
        },
        callback(r) {
            frappe.dom.unfreeze();

            if (r.exc) return;

            const mr = r.message;
            if (!mr || !mr.name) return;

            frappe.show_alert({
                message:   __("Material Request {0} created with {1} line(s).", [
                    mr.name,
                    (mr.items || []).length
                ]),
                indicator: "green"
            }, 6);

            frappe.set_route("Form", r.message.doctype, r.message.name);
        },
        error() {
            frappe.dom.unfreeze();
        }
    });
}

function call_create_other_accessories_mr(frm, schedule_date) {
    frappe.dom.freeze(__("Creating Material Request For Other Accessories..."));

    frappe.call({
        method: "cut_to_pack_v2.cut_to_pack.overrides.create_material_request_for_other_accessories.create_material_request_for_other_accessories",
        // ↑ Replace "your_app" with your actual app name
        args: {
            sales_order:   frm.doc.name,
            schedule_date: schedule_date
        },
        callback(r) {
            frappe.dom.unfreeze();

            if (r.exc) return;

            const mr = r.message;
            if (!mr || !mr.name) return;

            frappe.show_alert({
                message:   __("Material Request {0} created with {1} line(s).", [
                    mr.name,
                    (mr.items || []).length
                ]),
                indicator: "green"
            }, 6);

            frappe.set_route("Form", r.message.doctype, r.message.name);
        },
        error() {
            frappe.dom.unfreeze();
        }
    });
}





// ── Select Articles dialog ────────────────────────────────────────────────────
/**
 * Lets the user pick several Article + Size Range Template pairs at once.
 * One Sales Order Item row is added per size in each template, with the
 * template saved on the row (custom_size_range_template). Article + size
 * combinations already on the order are skipped, so it is safe to run again.
 */
function open_select_articles_dialog(frm) {
	const dialog = new frappe.ui.Dialog({
		title : __("Select Articles"),
		size  : "large",
		fields: [
			{
				fieldname  : "articles",
				fieldtype  : "Table",
				label      : __("Articles"),
				cannot_add_rows: false,
				in_place_edit  : true,
				reqd       : 1,
				data       : [{}],
				fields     : [
					{
						fieldname    : "article",
						fieldtype    : "Link",
						label        : __("Article"),
						options      : "Item",
						in_list_view : 1,
						reqd         : 1,
						columns      : 5,
						get_query    : () => ({ filters: [["item_group", "=", "Products"]] }),
					},
					{
						fieldname    : "size_range_template",
						fieldtype    : "Link",
						label        : __("Size Range Template"),
						options      : "Size Range Template",
						in_list_view : 1,
						reqd         : 1,
						columns      : 5,
					},
				],
			},
		],
		primary_action_label: __("Add Rows"),
		primary_action(values) {
			const selections = (values.articles || [])
				.filter(r => r.article || r.size_range_template)
				.map(r => ({ article: r.article, size_range_template: r.size_range_template }));

			if (!selections.length) {
				frappe.msgprint(__("Please add at least one Article."));
				return;
			}
			if (selections.some(r => !r.article || !r.size_range_template)) {
				frappe.msgprint(__("Every row needs both an Article and a Size Range Template."));
				return;
			}

			frappe.call({
				method: "cut_to_pack_v2.cut_to_pack.overrides.generate_items_from_size_range.get_rows_for_articles",
				args  : { selections },
				freeze        : true,
				freeze_message: __("Fetching sizes…"),
				callback(r) {
					const rows = (r && r.message) || [];
					const added = append_article_rows(frm, rows);
					dialog.hide();

					const skipped = rows.length - added;
					let message = __("{0} row(s) added.", [added]);
					if (skipped) {
						message += " " + __("{0} already on this order, skipped.", [skipped]);
					}
					frappe.show_alert({ message, indicator: added ? "green" : "orange" }, 5);
				},
			});
		},
	});

	dialog.show();
}


function append_article_rows(frm, rows) {
	purge_empty_rows(frm);

	// Article + size pairs already on the order
	const existing = new Set(
		(frm.doc.items || []).map(row => `${row.item_code}||${row.custom_size || ""}`)
	);

	let added = 0;
	rows.forEach(row => {
		const key = `${row.item_code}||${row.custom_size || ""}`;
		if (existing.has(key)) return;
		existing.add(key);

		const child = frm.add_child("items");
		frappe.model.set_value(child.doctype, child.name, {
			item_code                  : row.item_code,
			custom_size                : row.custom_size,
			custom_color               : row.custom_color,
			custom_style               : row.custom_style,
			custom_size_range_template : row.custom_size_range_template,
			uom                        : row.uom,
			qty                        : row.qty,
		});
		added++;
	});

	frm.refresh_field("items");
	return added;
}
 
 
// ── Purge empty rows ──────────────────────────────────────────────────────────
/**
 * Removes rows from the Sales Order Items child table that are completely
 * empty (no item_code, no qty, no custom_size). This handles the default
 * blank row Frappe auto-inserts when the child table is first rendered.
 * Rows that have any meaningful data are left untouched.
 */
function purge_empty_rows(frm) {
	const empty_rows = (frm.doc.items || []).filter(row =>
		!row.item_code &&
		!row.custom_size &&
		flt(row.qty) === 0
	);
 
	empty_rows.forEach(row => {
		frm.get_field("items").grid.grid_rows_by_docname[row.name]?.remove();
	});
}
