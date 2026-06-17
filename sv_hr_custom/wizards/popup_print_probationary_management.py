from odoo import fields, models


class ProbationaryManagementWizard(models.TransientModel):
    _name = "probationary.management.wizard"

    probationary_management_id = fields.Many2one(
        "probationary.management",
        required=True,
        string="Đánh giá thử việc",
        readonly=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Nhân viên",
        related="probationary_management_id.employee_id",
        readonly=True,
    )
    contract_id = fields.Many2one(
        "hr.version",
        string="Hợp đồng",
        required=True,
        domain="[('employee_id', '=', employee_id)]",
    )

    def action_print(self):
        self.ensure_one()
        self.probationary_management_id.contract_id = self.contract_id.id
        attachment_id = self.probationary_management_id.action_print_acceptance()

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id}?download=true",
            "target": "self",
        }
