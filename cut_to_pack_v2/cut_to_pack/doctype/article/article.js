// Client Script – DocType: Article
// Place this in Article's Client Script (Customize Form or via DocType JS file)

frappe.ui.form.on("Article", {

    // -----------------------------------------------------------------------
    // On form load / refresh
    // -----------------------------------------------------------------------
    refresh(frm) {
        // Show a clear indicator that Item sync happens automatically on save
        if (!frm.is_new()) {
            frm.set_intro(
                __("Saving this form will automatically create/update the linked Item and SKU Items."),
                "blue"
            );
        }
    },

    // -----------------------------------------------------------------------
    // Validate before save – mirrors server-side check for fast UX feedback
    // -----------------------------------------------------------------------
    validate(frm) {
        if (!frm.doc.article_code) {
            frappe.msgprint({
                title   : __("Missing Field"),
                message : __("Article Code is mandatory."),
                indicator: "red",
            });
            frappe.validated = false;
            return;
        }

        if (!frm.doc.article_name) {
            frappe.msgprint({
                title   : __("Missing Field"),
                message : __("Article Name is mandatory."),
                indicator: "red",
            });
            frappe.validated = false;
            return;
        }

        // Validate every SKU row
        const skuRows = frm.doc.article_sku || [];
        for (let i = 0; i < skuRows.length; i++) {
            const row     = skuRows[i];
            const rowNum  = i + 1;
            const missing = [];

            if (!(row.part_name || "").trim()) missing.push(__("Part Name"));
            if (!(row.sku_no    || "").trim()) missing.push(__("SKU No"));
            if (!(row.color     || "").trim()) missing.push(__("Color"));

            if (missing.length) {
                frappe.msgprint({
                    title   : __("Incomplete SKU Row"),
                    message : __("Row {0} in Article SKU is missing: {1}", [rowNum, missing.join(", ")]),
                    indicator: "red",
                });
                frappe.validated = false;
                return;
            }
        }
    },

    // -----------------------------------------------------------------------
    // Live SKU item_code preview in the child table
    // -----------------------------------------------------------------------
    article_code(frm) {
        _refresh_sku_previews(frm);
    },
});

// Child table events
frappe.ui.form.on("Article SKU", {
    part_name(frm, cdt, cdn) { _refresh_sku_preview(frm, cdt, cdn); },
    sku_no   (frm, cdt, cdn) { _refresh_sku_preview(frm, cdt, cdn); },
    color    (frm, cdt, cdn) { _refresh_sku_preview(frm, cdt, cdn); },
});

// -----------------------------------------------------------------------
// Helpers
// -----------------------------------------------------------------------

function _build_sku_code(article_code, sku_no, color, part_name) {
    return [article_code, sku_no, color, part_name]
        .map(v => (v || "").trim())
        .join("-");
}

function _refresh_sku_preview(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    if (!frm.doc.article_code) return;
    const preview = _build_sku_code(
        frm.doc.article_code,
        row.sku_no,
        row.color,
        row.part_name
    );
    // Store computed item_code preview in a read-only field if you have one,
    // e.g. custom_item_code_preview. Otherwise just use it for validation.
    // frappe.model.set_value(cdt, cdn, "custom_item_code_preview", preview);
    console.log("SKU item_code preview:", preview);
}

function _refresh_sku_previews(frm) {
    (frm.doc.article_sku || []).forEach(row => {
        _refresh_sku_preview(frm, row.doctype, row.name);
    });
}