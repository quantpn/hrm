from odoo import fields, models


class ProbationaryAsssessmentWizard(models.TransientModel):
    _name = "probationary.assessment.wizard"

    probationary_assessment_id = fields.Many2one(
        "probationary.assessment",
        required=True,
        string="Đánh giá thử việc",
        readonly=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Nhân viên",
        related="probationary_assessment_id.employee_id",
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
        self.probationary_assessment_id.contract_id = self.contract_id.id
        attachment_id = self.probationary_assessment_id.action_print_acceptance()

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id}?download=true",
            "target": "self",  # Hoặc 'new' nếu muốn mở tab mới
        }
