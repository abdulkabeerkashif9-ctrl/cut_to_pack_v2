frappe.ui.form.on('Price List', {
    custom_supplier: function(frm) {
        if (frm.doc.custom_supplier) {
            frm.set_value('price_list_name', frm.doc.custom_supplier);
        }
    },

    custom_customer: function(frm) {
        if (frm.doc.custom_customer) {
            frm.set_value('price_list_name', frm.doc.custom_customer);
        }
    }
});