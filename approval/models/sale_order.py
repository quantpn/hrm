from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    state = fields.Selection(
        selection_add=[
            ("approval", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("rejected", "Không duyệt"),
        ],
        ondelete={
            "approval": "set default",
            "approved": "set default",
            "rejected": "set default",
        },
    )

    def action_before_approved(self):
        print("action_before_approved")
        self.write({"state": "draft"})
        self.action_confirm()

    def action_after_approved(self):
        print("action_after_approved")
        self.write({"state": "sale"})

    def action_before_rejected(self):
        print("action_before_rejected")
        self.write({"state": "draft"})
        self.action_cancel()

    def action_after_rejected(self):
        print("action_after_rejected")
