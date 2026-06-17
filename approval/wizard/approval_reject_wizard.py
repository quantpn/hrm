# file: models/approval_reject_wizard.py
from odoo import models, fields


class ApprovalRejectWizard(models.TransientModel):
    _name = "approval.reject.wizard"
    _description = "Wizard từ chối phê duyệt"

    reason = fields.Char("Lý do từ chối", required=False)
    res_id = fields.Integer()  # ID của luồng duyệt (approval.approve)
    res_model = fields.Char()
    origin_res_id = fields.Integer()  # ID của bản ghi gốc
    origin_res_model = fields.Char()

    def action_reject(self):
        # 1. Ghi lý do vào phiếu gốc
        origin_rec = self.env[self.origin_res_model].browse(self.origin_res_id)
        if "reject_reason" in origin_rec._fields:
            origin_rec.write({"reject_reason": self.reason})
        # 2. Gọi logic từ chối của luồng duyệt
        approve_rec = self.env[self.res_model].browse(self.res_id)
        approve_id_from_context = self._context.get("approve_id")
        return approve_rec.approval_reject(
            origin_rec, reason=self.reason, approve_id=approve_id_from_context
        )
