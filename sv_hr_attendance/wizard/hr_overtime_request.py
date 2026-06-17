from odoo import fields, models


class HrOvertimeReason(models.TransientModel):
    _name = "hr.overtime.reason"
    _description = "Hr Overtime Reason"

    oq_id = fields.Many2one("hr.overtime.request", required=True)
    refuse_reason = fields.Text(string="Refuse Reason", required=True)

    def action_add_refuse_reason(self):
        self.oq_id.action_refuse_add_reason(self.refuse_reason)
        return {"type": "ir.actions.act_window_close"}
