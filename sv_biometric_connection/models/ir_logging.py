from odoo import fields, models, api


class IrLogging(models.Model):
    """Inherit the model to add field"""

    _inherit = "ir.logging"

    device_id = fields.Many2one("biometric.device.details", string="Biometric Device")
    pull_hand = fields.Boolean(string="Kéo thủ công", default=False)
    success_record = fields.Float(
        string="Bản ghi thành công",
    )
    failed_record = fields.Float(
        string="Bản ghi thất bại",
    )
    total_record = fields.Float(
        string="Tổng số bản ghi", compute="_compute_total_record"
    )

    @api.depends("success_record", "failed_record")
    def _compute_total_record(self):
        for record in self:
            total_record = 0
            if record.success_record and record.failed_record:
                total_record = record.success_record + record.failed_record
            record.total_record = total_record
