from odoo import models, fields


class HrLeaveAccrualPlan(models.Model):
    _inherit = "hr.leave.accrual.plan"

    code = fields.Char(
        string="Mã kế hoạch",
    )
