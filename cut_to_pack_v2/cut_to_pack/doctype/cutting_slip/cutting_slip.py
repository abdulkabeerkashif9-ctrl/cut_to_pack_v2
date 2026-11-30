# Copyright (c) 2026, Safdar Ali and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt
from frappe.model.document import Document
from cut_to_pack_v2.cut_to_pack.overrides.utils import get_doctypes_by_field
from frappe.model.naming import make_autoname


class CuttingSlip(Document):

    def on_submit(self):
        self.create_material_transfer()

    def create_material_transfer(self):
        """Create Material Transfer Stock Entry on Cutting Slip submit"""

        if self.cutting_slip_item:
            stock_entry = frappe.new_doc("Stock Entry")
            stock_entry.stock_entry_type = "Material Transfer"
            stock_entry.company = frappe.defaults.get_user_default("Company")
            stock_entry.custom_cutting_slip = self.name

            for row in self.cutting_slip_item:
                if not row.fabric_item:
                    continue

                stock_entry.append("items", {
                    "item_code"  : row.fabric_item,
                    "qty"        : flt(row.qty),
                    "batch_no"   : row.fabric_lot_no,
                    "s_warehouse": self.source_warehouse,
                    "t_warehouse": self.target_warehouse,
                })

            if not stock_entry.items:
                frappe.throw("No valid items to transfer.")

            stock_entry.insert()
            stock_entry.submit()

            frappe.msgprint(
                f"Material Transfer <b>{stock_entry.name}</b> created successfully.",
                indicator="green",
                alert=True
            )


    # def on_cancel(self):
    #     stock_entries = get_doctypes_by_field('Stock Entry', 'custom_cutting_slip', self.name)

    #     if stock_entries:
    #         for se_data in stock_entries:
    #             se = frappe.get_doc('Stock Entry', se_data.name)
    #             if se.docstatus == 1:  # Ensure the document is not already cancelled
    #                 se.cancel()
    #                 frappe.db.commit()
    #             else:
    #                 frappe.throw(f"Stock Entry {se.name} is already cancelled.")

    #             # Generate new name for amendment if required
    #             if se.amended_from:
    #                 new_name = f"{se.name.split('-')[0]}-{int(se.name.split('-')[-1]) + 1}"
    #             else:
    #                 new_name = f"{se.name}-1"

    #             make_autoname(new_name, 'Stock Entry')


				