/**
 * Material Request — Custom "Create PO" Button
 *
 * Placement : Frappe Client Script on doctype "Material Request"
 *
 * Logic:
 *   1. Validate the MR is submitted.
 *   2. Check for items missing custom_price_list → confirm-skip dialog.
 *   3. Call whitelisted Python method.
 *   4. Show a summary dialog of every PO created, with clickable links.
 */

frappe.ui.form.on("Material Request", {

	// ── Refresh: show button only on submitted docs ──────────────────────────
	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Fetch Rates"), () => fetch_rates_for_all_rows(frm))
				.removeClass("btn-default")
				.addClass("btn-info")
				.css({ "background-color": "#2490ef", "border-color": "#2490ef", "color": "#fff" });
		}

		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(
				__("Create PO"),
				() => mr_create_po_clicked(frm),
				__("Create")          // button group (optional – remove if you want it at top level)
			);
		}
	},
});


// Request types where the supplier is picked in a popup (keep in sync with the Python side).
const MR_SERVICE_REQUEST_TYPES = ["Knitting Services", "Dyeing Services", "Printing Services"];


// ── Main handler ─────────────────────────────────────────────────────────────
async function mr_create_po_clicked(frm) {

	// Knitting / Dyeing Services: pick one supplier for all rows in a popup
	if (MR_SERVICE_REQUEST_TYPES.includes(frm.doc.custom_request_for)) {
		mr_select_service_supplier(frm);
		return;
	}

	// 1. Gather rows missing a supplier
	const all_items   = frm.doc.items || [];
	const missing     = all_items.filter(r => !r.custom_price_list || !r.custom_price_list.trim());
	const has_valid   = all_items.some(r => r.custom_price_list && r.custom_price_list.trim());

	// Edge-case: ALL rows are missing supplier
	if (!has_valid) {
		frappe.msgprint({
			title:   __("No Supplier Found"),
			message: __("None of the items have a <b>Supplier </b> filled in. "
			           + "Please add suppliers before creating Purchase Orders."),
			indicator: "red",
		});
		return;
	}

	// 2. If some rows are missing, ask the user whether to skip them
	if (missing.length > 0) {
		const item_list_html = missing
			.map(r => `<li><b>${r.item_code}</b> — Row ${r.idx}</li>`)
			.join("");

		const confirmed = await new Promise(resolve => {
			frappe.confirm(
				__(`The following {0} item(s) have no Supplier Name and will be <b>skipped</b>:<br>
				   <ul style="margin-top:8px">${item_list_html}</ul>
				   <br>Do you want to continue and create POs for the remaining items?`,
				   [missing.length]),
				() => resolve(true),
				() => resolve(false)
			);
		});

		if (!confirmed) return;
	}

	// 3. Call the whitelisted Python method
	await mr_create_po(frm);
}


// ── Supplier popup for Knitting / Dyeing Services ────────────────────────────
function mr_select_service_supplier(frm) {
	// Pre-fill when every row already shares the same supplier
	const existing = [...new Set((frm.doc.items || []).map(r => (r.custom_price_list || "").trim()))];
	const default_supplier = existing.length === 1 ? existing[0] : "";

	const d = new frappe.ui.Dialog({
		title:  __("Select Supplier for {0}", [frm.doc.custom_request_for]),
		fields: [
			{
				fieldtype: "Link",
				fieldname: "supplier",
				label:     __("Supplier"),
				options:   "Supplier",
				reqd:      1,
				default:   default_supplier,
				description: __("Will be set on all {0} item row(s).", [(frm.doc.items || []).length]),
				get_query: () => ({ filters: { disabled: 0 } }),
			},
		],
		primary_action_label: __("Create PO"),
		async primary_action(values) {
			d.hide();
			await mr_create_po(frm, values.supplier);
		},
	});

	d.show();
}


// ── Server call + summary ────────────────────────────────────────────────────
async function mr_create_po(frm, supplier) {
	frappe.dom.freeze(__("Creating Purchase Orders…"));

	let result;
	try {
		result = await frappe.call({
			method: "cut_to_pack_v2.cut_to_pack.overrides.create_po_from_material_request.create_po_from_material_request",
			args:   { material_request: frm.doc.name, supplier: supplier || null },
			freeze: false,   // we're handling freeze manually
		});
	} catch (err) {
		frappe.dom.unfreeze();
		// frappe.call already shows server-side thrown errors via msgprint
		return;
	}

	frappe.dom.unfreeze();

	const data = result && result.message;
	if (!data) return;

	// Supplier was written to the item rows on the server
	if (supplier) frm.reload_doc();

	// 4. Build summary dialog
	show_po_summary_dialog(data);
}


// ── Summary dialog ────────────────────────────────────────────────────────────
function show_po_summary_dialog(data) {
	const { created, skipped_items, fully_ordered_items } = data;

	if (!created || created.length === 0) {
		frappe.msgprint({
			title:     __("No POs Created"),
			message:   __("No Purchase Orders were created. Please check item suppliers."),
			indicator: "orange",
		});
		return;
	}

	// Build rows HTML
	const rows_html = created.map((po, idx) => `
		<tr style="border-bottom: 1px solid var(--border-color);">
			<td style="padding: 8px 12px; font-weight: 500; color: var(--text-muted);">
				${idx + 1}
			</td>
			<td style="padding: 8px 12px;">
				<a href="/app/purchase-order/${encodeURIComponent(po.po_name)}"
				   target="_blank"
				   style="color: var(--primary); font-weight: 600; text-decoration: none;">
					${frappe.utils.escape_html(po.po_name)}
				</a>
			</td>
			<td style="padding: 8px 12px;">
				${frappe.utils.escape_html(po.supplier)}
			</td>
			<td style="padding: 8px 12px; text-align: center;">
				<span style="
					background: var(--bg-green);
					color: var(--text-on-green);
					border-radius: 10px;
					padding: 2px 10px;
					font-size: 12px;
					font-weight: 600;
				">${po.items_count} item${po.items_count !== 1 ? "s" : ""}</span>
			</td>
		</tr>
	`).join("");

	const skipped_html = skipped_items > 0
		? `<p style="margin-top: 14px; color: var(--text-muted); font-size: 13px;">
			⚠️ ${skipped_items} item(s) were skipped because they had no Supplier Name.
		   </p>`
		: "";

	const fully_ordered_html = fully_ordered_items > 0
		? `<p style="margin-top: 6px; color: var(--text-muted); font-size: 13px;">
			ℹ️ ${fully_ordered_items} item(s) were skipped because their full qty is already on other Purchase Orders.
		   </p>`
		: "";

	const dialog_body = `
		<div style="padding: 4px 0;">
			<p style="margin-bottom: 12px; color: var(--text-color);">
				<b>${created.length}</b> Purchase Order${created.length !== 1 ? "s" : ""} created successfully.
			</p>

			<table style="width: 100%; border-collapse: collapse; font-size: 13px;">
				<thead>
					<tr style="background: var(--subtle-fg); border-bottom: 2px solid var(--border-color);">
						<th style="padding: 8px 12px; text-align: left; color: var(--text-muted); font-weight: 600;">#</th>
						<th style="padding: 8px 12px; text-align: left; color: var(--text-muted); font-weight: 600;">PO Name</th>
						<th style="padding: 8px 12px; text-align: left; color: var(--text-muted); font-weight: 600;">Supplier</th>
						<th style="padding: 8px 12px; text-align: center; color: var(--text-muted); font-weight: 600;">Items</th>
					</tr>
				</thead>
				<tbody>
					${rows_html}
				</tbody>
			</table>

			${skipped_html}
			${fully_ordered_html}
		</div>
	`;

	const d = new frappe.ui.Dialog({
		title:  __("Purchase Orders Created"),
		fields: [
			{
				fieldtype: "HTML",
				fieldname: "summary_html",
				options:   dialog_body,
			},
		],
		primary_action_label: __("Open First PO"),
		primary_action() {
			const first = created[0];
			frappe.set_route("Form", "Purchase Order", first.po_name);
			d.hide();
		},
		secondary_action_label: __("Close"),
		secondary_action() {
			d.hide();
		},
	});

	d.show();
}



// UPDATE RATES=====================

const MR_ITEMS_CHILD_TABLE = 'items'; // standard Material Request child table

async function fetch_rates_for_all_rows(frm) {
    // console.log('=== fetch_rates_for_all_rows STARTED ===');

    let rows = frm.doc[MR_ITEMS_CHILD_TABLE] || [];
    // console.log('Total rows in table:', rows.length);

    if (rows.length === 0) {
        frappe.msgprint(__('No items found in the Items table.'));
        return;
    }

    let no_rate_found = [];
    let updated_count = 0;

    for (let row of rows) {
        // console.log('--- Processing row', row.idx, '| item_code:', JSON.stringify(row.item_code));

        if (!row.item_code) {
            // console.log('  SKIPPED: no item_code');
            continue;
        }

        let result = await frappe.db.get_list('Item Price', {
            filters: { item_code: row.item_code },
            fields: ['price_list_rate', 'price_list'],
            order_by: 'valid_from desc, creation desc',
            limit: 1
        });

        // console.log('  Item Price query result:', result);

        let rate = result && result.length > 0 ? result[0].price_list_rate : null;
        let price_list = result && result.length > 0 ? result[0].price_list : null;

        if (!rate) {
            // console.log('  NO RATE FOUND for this item — skipping');
            no_rate_found.push(`Row ${row.idx} (${row.item_code})`);
            continue;
        }

        // console.log('  Setting rate =', rate, '| price_list =', price_list);

        let rate_result = await frappe.model.set_value(row.doctype, row.name, 'rate', flt(rate));
        // console.log('  set_value(rate) result:', rate_result);

        let pl_result = await frappe.model.set_value(row.doctype, row.name, 'custom_price_list', price_list);
        // console.log('  set_value(custom_price_list) result:', pl_result);

        // console.log('  Row state AFTER set_value — rate:', row.rate, '| custom_price_list:', row.custom_price_list);

        updated_count++;
    }

    frm.refresh_field(MR_ITEMS_CHILD_TABLE);

    // console.log('=== fetch_rates_for_all_rows FINISHED ===');
    // console.log('updated_count:', updated_count, '| no_rate_found:', no_rate_found);

    let msg = __('{0} row(s) updated with the latest fetched rate.', [updated_count]);
    if (no_rate_found.length > 0) {
        msg += ' ' + __('No Item Price found for: {0}.', [no_rate_found.join('; ')]);
    }

    frappe.msgprint(msg);
}