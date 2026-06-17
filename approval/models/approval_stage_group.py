from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ApprovalStageGroup(models.Model):
    _name = "approval.stage.group"
    _description = "Approval Template Group"

    code = fields.Char(string="Mã nhóm", required=True)
    name = fields.Char(string="Tên nhóm", required=True)
    note = fields.Text(string="Ghi chú")

    @api.ondelete(at_uninstall=False)
    def unlink_record(self):
        record_linked = self.env["approval.stage"].search(
            [("approval_stage_group_id", "in", self.ids)]
        )
        if record_linked:
            raise UserError(
                _("Cannot delete this group because it's linked to approval stages")
            )
