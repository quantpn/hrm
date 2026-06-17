from odoo import fields, models


class ContactOfficialDraft(models.TransientModel):
    _name = "contract.official.draft"
    _description = "Contact Official Draft"

    contract_number = fields.Char("Số hợp đồng")
    employee_id = fields.Many2one("hr.employee", string="Nhân viên")
    date_start = fields.Date("Ngày bắt đầu", required=True)
    date_end = fields.Date("Kết thúc")
    staff_in_charge_ids = fields.Many2many("hr.employee", string="Nhân viên phụ trách")
    warning_contract = fields.Integer("Cảnh báo hết hạn hợp đồng")
    old_contract_id = fields.Many2one("hr.version", string="Hợp đồng cũ")

    def action_create_contract(self):
        contract = self.env["hr.version"].create(
            {
                "name": self.contract_number,
                "employee_id": self.employee_id.id,
                "contract_date_start": self.date_start,
                "contract_date_end": self.date_end,
                "staff_in_charge_ids": self.staff_in_charge_ids.ids,
                "contract_expiration": self.warning_contract,
                "contract_type_id": self.old_contract_id.contract_type_id.id,
                "department_id": self.old_contract_id.department_id.id,
                "job_id": self.old_contract_id.job_id.id,
                "wage": 0,
                "old_contract_id": self.old_contract_id.id
                if self.old_contract_id
                else False,
            }
        )
        contract.old_contract_id.process_contract = True
        return {
            "type": "ir.actions.act_window",
            "res_model": "hr.version",
            "res_id": contract.id,
            "view_mode": "form",
            "target": "current",
        }
