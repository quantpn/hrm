from odoo import fields, models, api
from datetime import datetime


class MonthlySalaryReward(models.Model):
    _name = "monthly.salary.reward"
    _description = "Bảng lương import thưởng"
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
        "monthly.salary.reward.line", "monthly_salary_id", string="Chi tiết bảng lương"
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
    _name = "monthly.salary.reward.line"
    _description = "Chi tiết Bảng lương import thưởng"

    _sql_constraints = [
        (
            "unique_employee_per_monthly_salary_reward",
            "unique(monthly_salary_id, employee_id)",
            "Mỗi nhân viên chỉ được khai báo một lần trong Bảng lương import thưởng này!",
        )
    ]

    monthly_salary_id = fields.Many2one(
        "monthly.salary.reward", "Chi tiết Bảng lương import thưởng", required=True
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
    sale_bonus = fields.Monetary(string="Thưởng doanh số", default=-1)
    days_opening_bonus = fields.Monetary(string="Thưởng 3 ngày Khai trương", default=-1)
    months_opening_bonus = fields.Monetary(
        string="Thưởng 3 tháng Khai trương", default=-1
    )
    quarterly_bonus = fields.Monetary(string="Thưởng quý", default=-1)
    service_bonus = fields.Monetary(string="Thưởng dịch vụ vận hành", default=-1)
    uniform_bonus = fields.Monetary(string="Thưởng đồng phục", default=-1)
    hot_order_bonus = fields.Monetary(string="Thưởng nóng đơn hàng", default=-1)
