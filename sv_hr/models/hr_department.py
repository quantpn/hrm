from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class HrDepartment(models.Model):
    _inherit = "hr.department"

    _sql_constraints = [
        (
            "uniq_code_department",
            "unique(code)",
            "Mã Phòng ban/Khu vực phải là duy nhất!",
        )
    ]

    bom = fields.Integer("Workforce Planning")
    code = fields.Char("Department Code")
    contract_template = fields.Selection(
        string="Contract Template",
        selection=[
            ("office", "Office"),
            ("business", "Business"),
            ("stock", "Stock"),
            ("purchase", "Purchase"),
        ],
    )
    manager_code = fields.Char(
        related="manager_id.employee_code", string="Mã quản lý phòng ban"
    )
    allowance_ids = fields.Many2many(
        "hr.allowance",
        "allowance_department_reel",
        "department_id",
        "allowance_id",
        string="Allowances",
    )
    planned_headcount = fields.Integer(string="Định biên nhân sự")
    division_id = fields.Many2one("sv.division", "Khối")
    branch_id = fields.Many2one("res.company", "Chi nhánh")
    branch_domain_ids = fields.Many2many(
        "res.company", compute="_compute_branch_domain"
    )

    @api.depends("company_id")
    def _compute_branch_domain(self):
        for rec in self:
            if rec.company_id:
                rec.branch_domain_ids = self.env["res.company"].search(
                    [("id", "child_of", rec.company_id.id)]
                )
            else:
                rec.branch_domain_ids = False

    def get_groups_by_department(self):
        groups = self.env["sv.employee.group"].search([("department_id", "=", self.id)])
        return {
            "self": {
                "id": self.id,
                "name": self.name,
                "planned_headcount": self.planned_headcount,
                "employees": self.total_employee,
                "color": self.color,
            },
            "groups": [
                {
                    "id": g.id,
                    "name": g.name,
                    "manager": g.manager_id.name,
                    "planned_headcount": g.planned_headcount,
                    "employees": g.total_employee,
                    "color": g.color,
                }
                for g in groups
            ],
        }

    def _compute_total_employee(self):
        emp_data = (
            self.env["hr.employee"]
            .sudo()
            ._read_group(
                [
                    ("department_id", "in", self.ids),
                    ("company_id", "in", self.env.companies.ids),
                    ("work_status", "=", "working"),
                ],
                ["department_id"],
                ["__count"],
            )
        )
        result = {department.id: count for department, count in emp_data}
        for department in self:
            department.total_employee = result.get(department.id, 0)

    def toggle_active(self):
        for dept in self:
            emp_count = self.env["hr.employee"].search_count(
                [("department_id", "=", dept.id), ("active", "=", True)]
            )
            if dept.active and emp_count > 0:
                raise ValidationError(
                    _(
                        "Không thể lưu trữ phòng ban %s vì vẫn còn %s nhân viên đang hoạt động trong đó."
                    )
                    % (dept.name, emp_count)
                )
        return super().toggle_active()

    @api.model
    def get_infor_employee_department(self):
        departments = self.search([])
        return [
            {"id": department.id, "name": department.name} for department in departments
        ]
