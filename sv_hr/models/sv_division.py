from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class SvDivision(models.Model):
    _name = "sv.division"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Khối phòng ban"

    _sql_constraints = [
        ("uniq_code_division", "unique(division_code)", "Mã Khối phải là duy nhất!"),
        ("uniq_name", "unique(name)", "Tên Khối phải là duy nhất!"),
    ]

    name = fields.Char("Tên", required=True)
    division_code = fields.Char(string="Mã khối", required=True, copy=False)
    manager_id = fields.Many2one(
        "hr.employee", string="Quản lý", tracking=True, check_company=True
    )
    manager_code = fields.Char(
        related="manager_id.employee_code", string="Mã quản lý khối"
    )
    total_employee = fields.Integer(
        compute="_compute_total_employee",
        string="Total Employee",
        export_string_translation=False,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Công ty",
        index=True,
        required=True,
        default=lambda self: self.env.company,
    )
    branch_domain_ids = fields.Many2many(
        "res.company", compute="_compute_branch_domain", string="Chi nhánh khả dụng"
    )

    color = fields.Integer(string="Color")
    planned_headcount = fields.Integer(string="Định biên nhân sự")
    active = fields.Boolean(string="Active", default=True, tracking=True)

    @api.depends("company_id")
    def _compute_branch_domain(self):
        for rec in self:
            if rec.company_id:
                rec.branch_domain_ids = self.env["res.company"].search(
                    [("id", "child_of", rec.company_id.id)]
                )
            else:
                rec.branch_domain_ids = False

    def _compute_total_employee(self):
        for division in self:
            domain = [
                ("division_id", "=", division.id),
                ("work_status", "=", "working"),
            ]
            if division.company_id:
                domain.append(("company_id", "=", division.company_id.id))
            division.total_employee = self.env["hr.employee"].search_count(domain)

    def action_employee_from_division(self):
        self.ensure_one()
        # Phân quyền: nếu user có quyền đọc hr.employee → dùng model đầy đủ
        if self.env["hr.employee"].has_access("read"):
            res_model = "hr.employee"
            search_view_id = self.env.ref("hr.view_employee_filter").id
        else:
            res_model = "hr.employee.public"
            search_view_id = self.env.ref("hr.hr_employee_public_view_search").id

        return {
            "name": _("Employees in Divison %s") % self.name,
            "type": "ir.actions.act_window",
            "res_model": res_model,
            "view_mode": "kanban,list,form",
            "views": [(False, "kanban"), (False, "list"), (False, "form")],
            "search_view_id": [search_view_id, "search"],
            "domain": [("division_id", "=", self.id)],  # Lọc theo nhóm
            "context": {
                "default_division_id": self.id,
                "search_default_division_id": self.id,
                "expand": 1,
            },
            "target": "current",
        }

    def get_departments_by_division(self):
        departments = self.env["hr.department"].search([("division_id", "=", self.id)])
        return {
            "self": {
                "id": self.id,
                "name": self.name,
                "employees": self.total_employee,
                "color": self.color,
            },
            "departments": [
                {
                    "id": d.id,
                    "name": d.name,
                    "planned_headcount": d.planned_headcount,
                    "employees": d.total_employee,
                    "color": d.color,
                }
                for d in departments
            ],
        }

    def toggle_active(self):
        for division in self:
            emp_count = self.env["hr.employee"].search_count(
                [
                    ("division_id", "=", division.id),
                    ("active", "=", True),
                ]
            )
            if division.active and emp_count > 0:
                raise ValidationError(
                    _(
                        "Không thể lưu trữ khối %s vì vẫn còn %s nhân viên đang hoạt động trong khối này."
                    )
                    % (division.name, emp_count)
                )
        return super().toggle_active()

    @api.model
    def get_infor_employee_division(self):
        divisiones = self.search([])
        return [{"id": division.id, "name": division.name} for division in divisiones]
