from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class EmployeeGroup(models.Model):
    _name = "sv.employee.group"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Employee Group"

    _sql_constraints = [
        (
            "uniq_code_employee_group",
            "unique(group_code)",
            "Mã Nhóm/Chi nhánh phải là duy nhất!",
        )
    ]

    name = fields.Char(string="Tên", required=True, tracking=True)
    group_code = fields.Char(string="Mã nhóm", required=True)
    manager_id = fields.Many2one(
        "hr.employee", string="Quản lý", tracking=True, check_company=True
    )
    superior_management_id = fields.Many2one(
        related="manager_id.parent_id", string="Quản lý cấp trên"
    )
    manager_code = fields.Char(
        related="manager_id.employee_code", string="Mã quản lý nhóm"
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
    branch_id = fields.Many2one("res.company", string="Chi nhánh")
    division_id = fields.Many2one("sv.division", string="Khối")
    department_id = fields.Many2one("hr.department", string="Thuộc phòng ban")
    insurance_area_id = fields.Many2one(
        "social.insurance.area", string="Vùng đóng BHXH"
    )
    color = fields.Integer(string="Color")
    planned_headcount = fields.Integer(string="Định biên nhân sự")
    address = fields.Char(
        string="Địa chỉ",
    )
    state_id = fields.Many2one("res.country.state", string="Tỉnh")
    phone_num = fields.Char("SĐT chi nhánh")
    is_business = fields.Boolean("Chi nhánh kinh doanh")
    required_shift = fields.Boolean("Yêu cầu phân ca")
    classify = fields.Char("Phân hạng")
    total_branch_area = fields.Float("Tổng diện tích chi nhánh (m2)")
    display_area = fields.Float("Diện tích trưng bày (m2)")
    warehouse_area = fields.Float("Tổng diện kho (m2)")
    front = fields.Float("Mặt tiền (m)")
    usable_area = fields.Float("DTSD (m2)")
    first_area = fields.Float("DTSD 1 sàn (m2)")
    target = fields.Float("Chỉ tiêu DTTB (trđ)")
    real = fields.Float("Thực tế DTTB (trđ)")
    floor = fields.Integer("Số mặt sàn")
    area_id = fields.Many2one("area.category", "Khu vực")
    active = fields.Boolean(string="Active", default=True, tracking=True)
    latitude = fields.Float("Vĩ độ", digits=(10, 7))
    longitude = fields.Float("Kinh độ", digits=(10, 7))
    distance_tolerance = fields.Float("Sai số cho phép (m)", default=1000.0)

    def toggle_active(self):
        for group in self:
            emp_count = self.env["hr.employee"].search_count(
                [
                    ("group_id", "=", group.id),
                    ("active", "=", True),
                ]
            )
            if group.active and emp_count > 0:
                raise ValidationError(
                    _(
                        "Không thể lưu trữ nhóm/ chi nhánh %s vì vẫn còn %s nhân viên đang hoạt động trong nhóm/ chi nhánh này."
                    )
                    % (group.name, emp_count)
                )
        return super().toggle_active()

    @api.onchange("division_id")
    def onchange_division_id(self):
        if self.division_id:
            self.department_id = False

    @api.depends("company_id")
    def _compute_branch_domain(self):
        for rec in self:
            if rec.company_id:
                rec.branch_domain_ids = self.env["res.company"].search(
                    [("id", "child_of", rec.company_id.id)]
                )
            else:
                rec.branch_domain_ids = False

    def action_employee_from_group(self):
        self.ensure_one()
        # Phân quyền: nếu user có quyền đọc hr.employee → dùng model đầy đủ
        if self.env["hr.employee"].has_access("read"):
            res_model = "hr.employee"
            search_view_id = self.env.ref("hr.view_employee_filter").id
        else:
            res_model = "hr.employee.public"
            search_view_id = self.env.ref("hr.hr_employee_public_view_search").id

        return {
            "name": _("Employees in Group %s") % self.name,
            "type": "ir.actions.act_window",
            "res_model": res_model,
            "view_mode": "kanban,list,form",
            "views": [(False, "kanban"), (False, "list"), (False, "form")],
            "search_view_id": [search_view_id, "search"],
            "domain": [("group_id", "=", self.id)],  # Lọc theo nhóm
            "context": {
                "default_group_id": self.id,
                "search_default_group_id": self.id,
                "expand": 1,
            },
            "target": "current",
        }

    @api.depends("company_id", "branch_id", "department_id")
    def _compute_total_employee(self):
        for group in self:
            domain = [("group_id", "=", group.id), ("work_status", "=", "working")]
            if group.company_id:
                domain.append(("company_id", "=", group.company_id.id))
            if group.branch_id:
                domain.append(("branch_id", "=", group.branch_id.id))
            if group.department_id:
                domain.append(("department_id", "=", group.department_id.id))
            group.total_employee = self.env["hr.employee"].search_count(domain)

    @api.model
    def get_infor_employee_group(self):
        groupes = self.search([])
        return [{"id": gr.id, "name": gr.name} for gr in groupes]
