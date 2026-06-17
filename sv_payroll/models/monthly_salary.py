from odoo import fields, models, api
from datetime import datetime


class MonthlySalary(models.Model):
    _name = "monthly.salary"
    _description = "Bảng lương import"
    _order = "id desc"
    # _sql_constraints = [
    #     (
    #         'unique_salary_month_year',
    #         'unique(month, year)',
    #         'Đã tồn tại bảng lương cho tháng và năm này!'
    #     )
    # ]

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
        "monthly.salary.line", "monthly_salary_id", string="Chi tiết bảng lương"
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
    _name = "monthly.salary.line"
    _description = "Chi tiết Bảng lương import"

    _sql_constraints = [
        (
            "unique_employee_per_monthly_salary",
            "unique(monthly_salary_id, employee_id)",
            "Mỗi nhân viên chỉ được khai báo một lần trong Bảng lương import này!",
        )
    ]

    monthly_salary_id = fields.Many2one(
        "monthly.salary", "Chi tiết Bảng lương import", required=True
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

    actual_performance_salary = fields.Monetary(
        string="Lương hiệu suất thực tế", default=-1
    )
    actual_performance_bonus = fields.Monetary(
        string="Thưởng hiệu quả thực tế", default=-1
    )
    day_salary = fields.Monetary(string="Lương sản lượng theo ngày công", default=-1)
    social_insurance = fields.Monetary(string="Mức đóng BHXH", default=-1)
    online_salary = fields.Monetary(string="Lương online", default=-1)
    leave_salary = fields.Monetary(string="Lương phép bù tồn", default=-1)
    back_pay = fields.Monetary(string="Các khoản thu nhập khác (chịu thuế)", default=-1)
    income_pay = fields.Monetary(string="Các khoản truy thu (chịu thuế)", default=-1)
    other_salary_after_tax = fields.Monetary(
        string="Các khoản cộng khác (sau thuế)", default=-1
    )
    transfer_one = fields.Monetary(string="Chuyển khoản 1 (TK công ty)", default=-1)
    coupon = fields.Char("MÃ COUPON")
