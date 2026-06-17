from odoo import fields, models, api
from odoo import Command


class HrAllowance(models.Model):
    _name = "hr.allowance"
    _description = "HR Allowance"

    name = fields.Char(string="Allowance", required=True)
    department_ids = fields.Many2many(
        "hr.department",
        "allowance_department_rel",
        "allowance_id",
        "department_id",
        string="Departments",
    )
    job_position_ids = fields.Many2many(
        "hr.job.position",
        "allowance_position_rel",
        "allowance_id",
        "position_id",
        string="Job Positions",
    )
    employee_ids = fields.Many2many(
        "hr.employee",
        "allowance_employee_rel",
        "allowance_id",
        "employee_id",
        string="Employees",
        domain="[('department_id', 'in', department_ids), ('job_position_id', 'in', position_ids)]",
        compute="_compute_employees",
    )
    allowance_line_ids = fields.One2many(
        "hr.allowance.line", "allowance_id", compute="_compute_line", store=True
    )
    description = fields.Text(string="Description")
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        required=True,
        default=lambda self: self.env.company.currency_id.id,
    )
    amount = fields.Monetary(string="Amount", currency_field="currency_id")

    @api.depends("job_position_ids", "department_ids")
    def _compute_employees(self):
        for rec in self:
            rec.employee_ids = self.env["hr.employee"].search(
                [
                    ("department_id", "in", rec.department_ids.ids),
                    ("job_position_id", "in", rec.job_position_ids.ids),
                ]
            )

    @api.depends("job_position_ids", "department_ids")
    def _compute_line(self):
        for rec in self:
            rec.allowance_line_ids = [Command.clear()] + [
                Command.create(
                    {
                        "allowance_id": rec.id,
                        "department_id": d.id,
                        "job_position_id": j.id,
                    }
                )
                for d in rec.department_ids
                for j in rec.job_position_ids
            ]
