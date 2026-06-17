from odoo import models, fields


class HelpdeskTage(models.Model):
    _inherit = "helpdesk.tag"

    priority = fields.Selection(
        [
            ("0", "Mức độ ưu tiên thấp"),
            ("1", "Ưu tiên trung bình"),
            ("2", "Ưu tiên cao"),
            ("3", "Khẩn cấp"),
        ],
        default="0",
        string="Mức độ ưu tiên",
    )
