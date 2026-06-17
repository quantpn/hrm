from odoo import models


class ResPartnerBank(models.Model):
    _inherit = "res.partner.bank"

    _sql_constraints = [
        ("uniq_acc_number", "unique(acc_number)", "Số tài khoản phải là duy nhất!"),
    ]
