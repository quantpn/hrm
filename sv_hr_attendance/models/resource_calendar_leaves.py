from odoo import models, api, fields


class ResourceCalendarLeaves(models.Model):
    _inherit = "resource.calendar.leaves"

    area_category_ids = fields.Many2many("area.category", string="Khu vực")

    """ Bỏ qua check approval khi THÊM/SỬA/XÓA ngày lễ (trả lại phép cho nhân viên) """

    @api.model_create_multi
    def create(self, vals_list):
        return super(
            __class__, self.with_context(approval_ignore_write_check=True)
        ).create(vals_list)

    def write(self, vals):
        """Bỏ qua check approval khi SỬA ngày lễ"""
        # pylint: disable=super-with-arguments
        return super(
            __class__, self.with_context(approval_ignore_write_check=True)
        ).write(vals)

    def unlink(self):
        """Bỏ qua check approval khi XÓA ngày lễ (trả lại phép cho nhân viên)"""
        # pylint: disable=super-with-arguments
        return super(
            __class__, self.with_context(approval_ignore_write_check=True)
        ).unlink()
