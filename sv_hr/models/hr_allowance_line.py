from odoo import fields, models


class HrAllowanceLineEmployees(models.Model):
    _name = "hr.allowance.line"
    _description = "Allowance line"

    allowance_id = fields.Many2one(
        "hr.allowance", string="Allowance", ondelete="cascade", required=True
    )
    department_id = fields.Many2one(
        "hr.department", string="Departments", ondelete="cascade", required=True
    )
    job_position_id = fields.Many2one(
        "hr.job.position", string="Job Positions", ondelete="cascade", required=True
    )
    currency_id = fields.Many2one(
        "res.currency", string="Currency", related="allowance_id.currency_id"
    )
    name = fields.Char(string="Name", related="allowance_id.name")
    amount = fields.Monetary(string="Amount", related="allowance_id.amount")
    description = fields.Text(string="Description", related="allowance_id.description")
