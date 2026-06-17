from odoo import fields, models


class InsurancePremiumRate(models.Model):
    _name = "insurance.premium.rate"
    _description = "Tỷ lệ đóng bảo hiểm"

    social_ins_company = fields.Float("BHXH Công ty nộp(%)")
    social_ins_employee = fields.Float("BHXH Nhân viên nộp(%)")
    union_fund_company = fields.Float("Quỹ công đoàn Công ty nộp(%)")
    union_fund_employee = fields.Float("Quỹ công đoàn Nhân viên nộp(%)")
    currency_id = fields.Many2one(
        "res.currency",
        string="Tiền tệ",
        default=lambda self: self.env.company.currency_id,
    )
    self_deduction = fields.Monetary("Giảm trừ bản thân", currency_field="currency_id")
    dependent_deduction = fields.Monetary(
        "Giảm trừ người phụ thuộc", currency_field="currency_id"
    )
