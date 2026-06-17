from odoo import fields, models, api
from datetime import datetime


class Monthlyreward(models.Model):
    _name = "monthly.reward"
    _description = "Thưởng doanh số"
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
        "monthly.reward.line", "monthly_reward_id", string="Chi tiết bảng thưởng"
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


class MonthlyrewardLine(models.Model):
    _name = "monthly.reward.line"
    _description = "Chi tiết Thưởng doanh số"

    _sql_constraints = [
        (
            "unique_employee_per_monthly_reward",
            "unique(monthly_reward_id, employee_id)",
            "Mỗi nhân viên chỉ được khai báo một lần trong Thưởng doanh số này!",
        )
    ]

    monthly_reward_id = fields.Many2one(
        "monthly.reward", "Chi tiết Thưởng doanh số", required=True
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
    target_sales = fields.Monetary(string="Doanh số khoán")
    achieved_sales = fields.Monetary(string="Doanh số thực đạt")
    reward_sales = fields.Monetary(string="Doanh thu tính thưởng")
    achievement_rate = fields.Float(
        string="Tỷ lệ hoàn thành (%)", compute="compute_achievement_rate", store=True
    )

    @api.depends("target_sales", "achieved_sales")
    def compute_achievement_rate(self):
        for record in self:
            if record.target_sales > 0:
                record.achievement_rate = round(
                    record.achieved_sales / record.target_sales, 2
                )
            else:
                record.achievement_rate = 0
