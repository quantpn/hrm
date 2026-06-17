from odoo import fields, models


class HrContractType(models.Model):
    _inherit = "hr.contract.type"

    code_contract_type = fields.Selection(
        [
            ("stuff", "Chưa phân loại"),
            ("trial", "Thử việc"),
            ("official", "Chính thức"),
        ],
        string="Mã loại hợp đồng",
        required=True,
        default="stuff",
    )
