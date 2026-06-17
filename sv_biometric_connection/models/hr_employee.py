from odoo import fields, models, api
from odoo.exceptions import ValidationError


class HrEmployee(models.Model):
    """Inherit the model to add field"""

    _inherit = "hr.employee"

    device_id_num = fields.Char(
        string="Biometric Device ID", help="Give the biometric device id", tracking=True
    )

    @api.constrains("device_id_num")
    def _check_unique_device_pair(self):
        for rec in self.filtered(lambda r: r.device_id_num):
            duplicate = self.search(
                [
                    ("device_id_num", "=", rec.device_id_num),
                    ("id", "!=", rec.id),
                ],
                limit=1,
            )
            if duplicate:
                raise ValidationError(
                    f"Mã '{rec.device_id_num}' đã tồn tại cho nhân viên khác."
                )
