// Client Script — DocType: Item
// Place this in:
//   cut_to_pack_v2/cut_to_pack/public/js/item_sku.js   (registered via hooks.py)
// OR paste directly into a Frappe Client Script record for DocType "Item".

const SKU_ITEM_GROUP = "SKU Items"; // Default Item Group for all created SKU items

frappe.ui.form.on("Item", {
	refresh(frm) {
		frm.add_custom_button(__("Create Article SKU Items"), () => {
			create_sku_items(frm);
		});
	},
});

function create_sku_items(frm) {
	const sku_rows = (frm.doc.article_sku || []).filter(
		(r) => r.part_name && r.sku_no && r.color
	);

	if (!sku_rows.length) {
		frappe.msgprint({
			title    : __("No Article SKU Rows"),
			message  : __("Please add at least one complete row in the Article SKU table (part_name, sku_no, color) before creating items."),
			indicator: "orange",
		});
		return;
	}

	const payload = sku_rows.map((r) => ({
		part_name: r.part_name,
		sku_no   : r.sku_no,
		color    : r.color,
	}));

	frappe.call({
		method  : "cut_to_pack_v2.cut_to_pack.overrides.item_sku.create_sku_items",
		args    : {
			item_code : frm.doc.item_code,
			sku_rows  : JSON.stringify(payload),
			item_group: SKU_ITEM_GROUP,
		},
		freeze        : true,
		freeze_message: __("Creating Article SKU Items, please wait…"),
		callback(r) {
			if (!r.message) return;
			const { created = [], already_exist = [] } = r.message;
			show_result_dialog(created, already_exist);
		},
	});
}

function show_result_dialog(created, already_exist) {
	let html = "";

	if (created.length) {
		html += `
			<div style="margin-bottom:14px;">
				<div style="display:flex;align-items:center;gap:8px;
					font-weight:600;color:#2e7d32;font-size:14px;margin-bottom:8px;">
					<span style="font-size:18px;">✅</span>
					${__("{0} Item(s) Created Successfully", [created.length])}
				</div>
				<ul style="margin:0;padding-left:20px;font-size:13px;color:#333;">
					${created.map((c) => `<li style="margin-bottom:3px;">${frappe.utils.escape_html(c)}</li>`).join("")}
				</ul>
			</div>`;
	}

	if (already_exist.length) {
		html += `
			<div>
				<div style="display:flex;align-items:center;gap:8px;
					font-weight:600;color:#b45309;font-size:14px;margin-bottom:8px;">
					<span style="font-size:18px;">⚠️</span>
					${__("{0} Item(s) Already Exist", [already_exist.length])}
				</div>
				<ul style="margin:0;padding-left:20px;font-size:13px;color:#555;">
					${already_exist.map((c) => `<li style="margin-bottom:3px;">${frappe.utils.escape_html(c)}</li>`).join("")}
				</ul>
			</div>`;
	}

	if (!created.length && !already_exist.length) {
		html = `<p style="color:#888;">${__("No items were processed.")}</p>`;
	}

	const d = new frappe.ui.Dialog({
		title                : __("Article SKU Items — Result"),
		fields               : [{ fieldtype: "HTML", options: html }],
		primary_action_label : __("Close"),
		primary_action()     { d.hide(); },
	});

	d.show();
}