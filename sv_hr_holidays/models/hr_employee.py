from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    allocation_remaining = fields.Float(
        string="Số ngày phép còn lại",
        compute="_compute_allocation_remaining_float",
        store=False,
    )

    allocation_total = fields.Float(
        string="Tổng số ngày phép",
        compute="_compute_allocation_remaining_float",
        store=False,
    )

    @api.depends("allocation_display", "allocation_remaining_display")
    def _compute_allocation_remaining_float(self):
        for rec in self:
            try:
                rec.allocation_remaining = float(
                    rec.allocation_remaining_display or 0.0
                )
                rec.allocation_total = float(rec.allocation_display or 0.0)
            except (ValueError, TypeError):
                rec.allocation_remaining = 0.0
                rec.allocation_total = 0.0
