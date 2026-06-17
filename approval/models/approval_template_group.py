from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ApprovalTemplateGroup(models.Model):
    _name = "approval.template.group"
    _description = "Approval Template Group"

    code = fields.Char(string="Mã nhóm", required=True)
    name = fields.Char(string="Tên nhóm", required=True)
    note = fields.Text(string="Ghi chú")

    @api.ondelete(at_uninstall=False)
    def unlink_record(self):
        record_linked = self.env["approval.template"].search(
            [("approval_template_group_id", "in", self.ids)]
        )
        if record_linked:
            raise UserError(
                _("Cannot delete this group because it's linked to approval templates")
            )
