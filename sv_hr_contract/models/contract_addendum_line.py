from odoo import models, fields


class ContractAddendumLine(models.Model):
    _name = "hr.contract.addendum.line"
    _description = "Contract Addendum Line"

    income_and_welfare = fields.Selection(
        [
            ("social_insurance_salary", "Social Insurance Salary"),
            ("kpi_salary", "Performance-based Salary (KPIs)"),
            ("other_bonus", "Other Bonus"),
            ("relocation_support", "Relocation Support (B1)"),
            ("commission_bonus", "Sales Commission/Bonus (B2)"),
            ("special_support", "Special Support (B3)"),
            ("attendance_allowance", "Attendance Allowance"),
            ("meal_support", "Meal Support"),
        ],
        string="Income and Welfare",
    )

    kind_of_income = fields.Selection(
        [("monthly_income", "Monthly Income"), ("other_income", "Other Income")],
        string="Kind of Income",
    )
    note = fields.Text(string="Note")
    addendum_id = fields.Many2one(
        "hr.contract.addendum", string="Addendum", ondelete="cascade"
    )
