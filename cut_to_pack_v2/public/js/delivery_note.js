frappe.ui.form.on("Delivery Note", {
	refresh(frm) {
		if (
			!frm.doc.is_return
			&& (frm.doc.status != "Closed" || frm.is_new())
			&& frm.has_perm("write")
			&& frappe.model.can_read("Packing List")
			&& frm.doc.docstatus === 0
		) {
			frm.add_custom_button(
				__("Packing List"),
				function () {
					if (!frm.doc.customer) {
						frappe.throw({
							title: __("Mandatory"),
							message: __("Please Select a Customer"),
						});
					}

					erpnext.utils.map_current_doc({
						method: "cut_to_pack_v2.cut_to_pack.doctype.packing_list.packing_list.make_delivery_note",
						source_doctype: "Packing List",
						target: frm,
						setters: {
							customer: frm.doc.customer,
						},
						get_query_filters: {
							docstatus: 1,
							status: "Not Delivered",
						},
					});
				},
				__("Get Items From")
			);
		}

		if (
			!frm.doc.is_return
			&& (frm.doc.status != "Closed" || frm.is_new())
			&& frm.has_perm("write")
			&& frappe.model.can_read("Multi Packing List")
			&& frm.doc.docstatus === 0
		) {
			frm.add_custom_button(
				__("Multi Packing List"),
				function () {
					if (!frm.doc.customer) {
						frappe.throw({
							title: __("Mandatory"),
							message: __("Please Select a Customer"),
						});
					}

					// Multi Packing List has no Customer field of its own (it can
					// bundle Sales Orders from more than one customer), so the
					// customer filter is resolved server-side via a custom search
					// query (over the Sales Orders child table) instead of a plain
					// field filter. Passing `setters` as an array (rather than the
					// usual {fieldname: value} object) both shows a Customer filter
					// in the dialog and adds a "Customer" column to the results.
					erpnext.utils.map_current_doc({
						method: "cut_to_pack_v2.cut_to_pack.doctype.multi_packing_list.multi_packing_list.make_delivery_note",
						source_doctype: "Multi Packing List",
						target: frm,
						setters: [
							{
								fieldtype: "Link",
								fieldname: "customer",
								label: __("Customer"),
								options: "Customer",
								default: frm.doc.customer,
							},
						],
						get_query_method: "cut_to_pack_v2.cut_to_pack.doctype.multi_packing_list.multi_packing_list.multi_packing_list_query",
						get_query_filters: {
							docstatus: 1,
							status: "Not Delivered",
						},
					});
				},
				__("Get Items From")
			);
		}

		// Remove "Pick List" from "Get Items From" if any app has added it there.
		// Deferred so it runs after every other app's refresh handler has had a chance to add it.
		setTimeout(() => {
			frm.remove_custom_button(__("Pick List"), __("Get Items From"));
		}, 0);
	},
});
