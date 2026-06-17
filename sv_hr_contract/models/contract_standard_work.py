from odoo import fields, models
from datetime import datetime


class ContractStandardWork(models.Model):
    _name = "contract.standard.work"
    _description = "Công chuẩn"
    _order = "id desc"

    contract_id = fields.Many2one("hr.version", "Hợp đồng", required=True)
    month = fields.Selection(
        [(str(i), f"Tháng {i}") for i in range(1, 13)],
        string="Tháng",
        required=True,
        tracking=True,
    )
    year = fields.Integer(
        string="Năm",
        required=True,
        default=lambda self: datetime.now().year,
        tracking=True,
    )
    standard_work = fields.Float("Công chuẩn (ngày)", required=True)
