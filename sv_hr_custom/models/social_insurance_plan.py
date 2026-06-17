from odoo import fields, models


class SocialInsurancePlan(models.Model):
    _name = "social.insurance.plan"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Phương án bảo hiểm xã hội"

    name = fields.Char(string="Tên phương án", required=True)
    code = fields.Char("Mã phương án", required=True)
    adjustment_type = fields.Selection(
        [
            ("increase_labor", "Tăng lao động"),
            ("increase_salary", "Tăng mức lương"),
            ("decrease_labor", "Giảm lao động"),
            ("decrease_salary", "Giảm mức lương"),
            ("other", "Khác"),
        ],
        string="Loại khai báo",
        required=True,
    )
