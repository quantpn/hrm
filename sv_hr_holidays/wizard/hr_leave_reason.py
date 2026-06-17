from odoo import fields, models, _
from odoo.exceptions import UserError


class HrLeaveReason(models.TransientModel):
    _name = "hr.leave.reason"
    _description = "Hr Leave Reason"

    leave_id = fields.Many2one("hr.leave", required=True)
    refuse_reason = fields.Text(string="Refuse Reason")

    def action_add_refuse_reason(self):
        self.env["hr.leave"].browse(self.leave_id.id).write(
            {
                "refuse_reason": self.refuse_reason,
            }
        )
        if self.leave_id.refuse_reason:
            self.leave_id.action_refuse()
        else:
            raise UserError(_("Refuse reason cannot be empty"))
        return {"type": "ir.actions.act_window_close"}
