from odoo import fields, models, api


class HrLeaveAccrualPlanLevel(models.Model):
    _inherit = "hr.leave.accrual.level"
    _description = "Accrual Plan"

    frequency = fields.Selection(
        selection_add=[
            ("5yearly", "Every 5 years"),
        ],
        ondelete={
            "5yearly": "cascade",
        },
    )
    warning_of_accrual_validity = fields.Boolean(
        string="Cảnh báo hiệu lực tích luỹ",
        help="Khi cảnh báo hiệu lực tích luỹ được chọn, nhân sự sẽ nhận được cảnh báo đầu tháng để xử dụng hết số phép trước khi đến ngày hết hiệu lực",
    )
    warning_of_accrual_validity_count = fields.Integer(
        "Thời gian cảnh báo", default="1"
    )
    warning_of_accrual_validity_type = fields.Selection(
        related="accrual_validity_type", store=True
    )

    @api.onchange("accrual_validity")
    def _onchange_accrual_validity(self):
        self.warning_of_accrual_validity = False
