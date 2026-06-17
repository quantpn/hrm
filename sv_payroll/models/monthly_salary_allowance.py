from odoo import fields, models, api
from datetime import datetime


class MonthlySalaryAllowance(models.Model):
    _name = "monthly.salary.allowance"
    _description = "Bảng lương import phụ cấp"
    _order = "id desc"

    name = fields.Char(string="Tên", required=True)
    month = fields.Selection(
        [(str(i), f"Tháng {i}") for i in range(1, 13)],
        string="Tháng",
        required=True,
        tracking=True,
    )
    year = fields.Integer(
        string="Năm",
        required=True,
        default=lambda self: datetime.now().year,
        tracking=True,
    )
    line_ids = fields.One2many(
        "monthly.salary.allowance.line",
        "monthly_salary_id",
        string="Chi tiết bảng lương",
    )
    type = fields.Selection(
        [
            ("business", "Khối kinh doanh"),
            ("office", "Khối văn phòng"),
            ("inventory", "Kho"),
        ],
        default="business",
        string="Loại",
    )
    area_category_id = fields.Many2one("area.category", string="Khu vực", required=True)
    allowed_area_ids = fields.Many2many(
        "area.category", compute="_compute_allowed_areas", string="Khu vực khả dụng"
    )

    @api.depends("type")
    def _compute_allowed_areas(self):
        user = self.env.user
        is_privileged = (
            user.has_group("base.group_system")
            or user.has_group("sv_security.sv_hr_manager")
            or user.has_group("sv_security.sv_director")
        )
        for rec in self:
            domain = [("type", "=", rec.type)]
            if not is_privileged and user.has_group("sv_security.sv_c_and_b_manager"):
                domain.append(("cb_manager_user_ids", "in", [user.id]))
            areas = self.env["area.category"].search(domain)
            rec.allowed_area_ids = areas


class MonthlySalaryLine(models.Model):
    _name = "monthly.salary.allowance.line"
    _description = "Chi tiết Bảng lương import phụ cấp"

    _sql_constraints = [
        (
            "unique_employee_per_monthly_salary_allowance",
            "unique(monthly_salary_id, employee_id)",
            "Mỗi nhân viên chỉ được khai báo một lần trong Bảng lương import phụ cấp này!",
        )
    ]

    monthly_salary_id = fields.Many2one(
        "monthly.salary.allowance", "Chi tiết Bảng lương import phụ cấp", required=True
    )
    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", readonly=True
    )
    old_employee_code = fields.Char(
        string="Mã nhân viên cũ",
        related="employee_id.old_employee_code",
    )
    department_id = fields.Many2one(
        related="employee_id.department_id",
        string="Phòng ban",
    )
    division_id = fields.Many2one(
        related="employee_id.division_id",
    )
    group_id = fields.Many2one(
        related="employee_id.group_id",
        string="Nhóm/Chi nhánh",
    )
    job_id = fields.Many2one(related="employee_id.job_id", string="Chức danh")
    currency_id = fields.Many2one(
        "res.currency",
        default=lambda self: self.env.company.currency_id,
        string="Tiền tệ",
    )
    other_one_allowance = fields.Monetary(string="Phụ cấp khác 1", default=-1)
    other_two_allowance = fields.Monetary(string="Phụ cấp khác 2", default=-1)
    other_three_allowance = fields.Monetary(string="Phụ cấp khác 3", default=-1)
    night_shift_allowance = fields.Monetary("Phụ cấp ca đêm", default=-1)
    opening_support_allowance = fields.Monetary(
        string="Phụ cấp hỗ trợ khai trương", default=-1
    )
    opening_allowance = fields.Monetary(string="Phụ cấp khai trương", default=-1)
    inventory_allowance = fields.Monetary(string="Phụ cấp kiểm kê", default=-1)
    tet_allowance = fields.Monetary(string="Phụ cấp Tết", default=-1)
    other_four_allowance = fields.Monetary(string="Phụ cấp khác 4", default=-1)
    other_five_allowance = fields.Monetary(string="Phụ cấp khác 5", default=-1)
    seasonal_allowance = fields.Monetary(string="Phụ cấp mùa vụ", default=-1)
    route_allowance = fields.Monetary(string="Phụ cấp tuyến", default=-1)
    overroad_allowance = fields.Monetary(
        string="Phụ cấp vượt tiêu chuẩn km", default=-1
    )
    computer_allowance = fields.Monetary("Phụ cấp máy tính", default=-1)
    tools_allowance = fields.Monetary("Phụ cấp CCDC khác", default=-1)
    concurrent_allowance = fields.Monetary("Phụ cấp kiêm nhiệm", default=-1)
    special_allowance = fields.Monetary("Phụ cấp đặc thù", default=-1)
    accommodation_allowance = fields.Monetary("Phụ cấp lưu trú", default=-1)
    road_allowance = fields.Monetary("Phụ cấp cung đường", default=-1)
    cashier_allowance = fields.Monetary("Phụ cấp thu ngân", tracking=True, default=-1)
