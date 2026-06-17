from odoo import fields, models


class ApproveProgress(models.Model):
    _name = "approval.progress"
    _description = "Approve Progress"
    _order = "id asc"

    approval_template_id = fields.Many2one("approval.template", "Tờ trình")
    step_approval_id = fields.Many2one("approval.stage", "Bước duyệt")
    approval_user_ids = fields.Many2many("res.users", string="Người phê duyệt")
    description = fields.Char("Mô tả")
    progress_check = fields.Boolean("Tiến trình", default=False)
    progress_status = fields.Selection(
        [
            ("not_approve", "Chưa duyệt"),
            ("approving", "Đang duyệt"),
            ("approved", "Đã duyệt"),
            ("rejected", "Không duyệt"),
        ],
        "Trạng thái",
        default="not_approve",
    )
    active = fields.Boolean(
        default=True,
        help="By unchecking the active field, you may hide a fiscal position without deleting it.",
    )
    approve_user_id = fields.Many2one("res.users", "Người duyệt")
