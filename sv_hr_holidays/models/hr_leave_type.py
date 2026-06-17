from odoo import models, fields, api
from odoo.exceptions import ValidationError


class HolidaysTypeInherit(models.Model):
    _inherit = "hr.leave.type"
    _description = "Time Off Type"

    type = fields.Selection(
        [("leave", "Nghỉ phép"), ("overtime", "Tăng ca"), ("work", "Phiếu công tác")],
        string="Phân loại",
        default="leave",
    )
    x_leave_type_code = fields.Char("Mã loại nghỉ phép")

    @api.constrains("name")
    def _check_unique_name(self):
        for rec in self:
            domain = [("name", "=", rec.name)]
            if rec.id:
                domain.append(("id", "!=", rec.id))
            if self.search_count(domain):
                raise ValidationError("Tên loại nghỉ phép phải là duy nhất!")

    def _compute_display_name(self):
        for record in self:
            record.display_name = record.name
