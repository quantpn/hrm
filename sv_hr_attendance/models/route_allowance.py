from odoo import models, fields, api


class RouteAllowance(models.Model):
    _name = "hr.route.allowance"
    _description = "Route Allowance"

    name = fields.Char(string="Tên tuyến đường", required=True)
    allowance_amount = fields.Monetary(string="Allowance", currency_field="currency_id")
    work_day_count = fields.Float(string="Days of Work")
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id,
    )
    details = fields.Text(string="Chi tiết tuyến đường")
    code = fields.Char(
        string="Mã tuyến đường",
        required=True,
        help="Mã định danh duy nhất cho tuyến đường",
    )
    display_name = fields.Char(
        string="Display Name", compute="_compute_display_name", store=True
    )

    _sql_constraints = [
        ("unique_code", "UNIQUE(code)", "Mã tuyến đường phải là duy nhất!")
    ]

    @api.depends("name", "code")
    def _compute_display_name(self):
        for rec in self:
            if rec.code:
                rec.display_name = f"[{rec.code}] {rec.name}"
            else:
                rec.display_name = rec.name
