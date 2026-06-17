from odoo import models, fields


class HelpdeskStage(models.Model):
    _inherit = "helpdesk.stage"

    code = fields.Char(
        string="Mã giai đoạn", help="Mã giai đoạn giúp phân biệt các giai đoạn với nhau"
    )
