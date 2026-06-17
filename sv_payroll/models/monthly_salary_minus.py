from odoo import fields, models, api
from datetime import datetime


class MonthlySalaryminus(models.Model):
    _name = "monthly.salary.minus"
    _description = "Bảng lương import truy thu"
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
        "monthly.salary.minus.line", "monthly_salary_id", string="Chi tiết bảng lương"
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
    _name = "monthly.salary.minus.line"
    _description = "Chi tiết Bảng lương import truy thu"

    _sql_constraints = [
        (
            "unique_employee_per_monthly_salary_minus",
            "unique(monthly_salary_id, employee_id)",
            "Mỗi nhân viên chỉ được khai báo một lần trong Bảng lương import truy thu này!",
        )
    ]

    monthly_salary_id = fields.Many2one(
        "monthly.salary.minus", "Chi tiết Bảng lương import truy thu", required=True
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
    salary_advance = fields.Monetary(string="Tạm ứng lương", default=-1)
    minus_inventory = fields.Monetary(string="Truy thu kiểm kê", default=-1)
    minus_accounting_department = fields.Monetary(
        string="Truy thu phòng kế toán", default=-1
    )
    minus_violations = fields.Monetary(string="Chế tài vi phạm", default=-1)
    minus_timekeeping = fields.Monetary(string="Các khoản trừ khác", default=-1)
    minus_other = fields.Monetary(string="Truy thu khác", default=-1)
    hold_salary = fields.Monetary(string="Tạm giữ lương", default=-1)
