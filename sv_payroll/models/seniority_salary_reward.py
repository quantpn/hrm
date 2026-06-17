from odoo import fields, models
from datetime import datetime


class SenioritySalaryReward(models.Model):
    _name = "seniority.salary.reward"
    _description = "Thưởng cuối năm"
    _order = "year desc, id desc"

    name = fields.Char(
        string="Tên bảng thưởng", required=True, help="Ví dụ: Thưởng thâm niên Tết 2026"
    )
    year = fields.Integer(
        string="Năm", required=True, default=lambda self: datetime.now().year
    )
    area_category_id = fields.Many2one(
        "area.category",
        string="Khu vực",
    )
    line_ids = fields.One2many(
        "seniority.salary.reward.line", "reward_id", string="Chi tiết thưởng"
    )
    allowed_area_ids = fields.Many2many(
        "area.category", compute="_compute_allowed_areas", string="Khu vực khả dụng"
    )

    def _compute_allowed_areas(self):
        user = self.env.user
        is_privileged = (
            user.has_group("base.group_system")
            or user.has_group("sv_security.sv_hr_manager")
            or user.has_group("sv_security.sv_director")
        )
        for rec in self:
            domain = []
            if not is_privileged and user.has_group("sv_security.sv_c_and_b_manager"):
                domain.append(("cb_manager_user_ids", "in", [user.id]))
            areas = self.env["area.category"].search(domain)
            rec.allowed_area_ids = areas


class SenioritySalaryRewardLine(models.Model):
    _name = "seniority.salary.reward.line"
    _description = "Chi tiết Thưởng cuối năm"

    reward_id = fields.Many2one(
        "seniority.salary.reward",
        string="Bảng thưởng",
        ondelete="cascade",
        required=True,
    )
    employee_id = fields.Many2one("hr.employee", string="Nhân viên", required=True)
    seniority = fields.Float(
        string="Thâm niên",
    )
    amount = fields.Monetary(string="Số tiền thưởng", currency_field="currency_id")
    employee_code = fields.Char(
        related="employee_id.employee_code",
        string="Mã nhân viên",
    )
    old_employee_code = fields.Char(
        related="employee_id.old_employee_code",
        string="Mã nhân viên cũ",
    )
    job_id = fields.Many2one(
        related="employee_id.job_id",
        string="Chức danh",
    )
    group_id = fields.Many2one(
        related="employee_id.group_id",
        string="Nhóm/Chi nhánh",
    )
    department_id = fields.Many2one(
        related="employee_id.department_id",
        string="Phòng ban",
    )
    division_id = fields.Many2one(
        related="employee_id.division_id",
        string="Khối",
    )
    onboard_time = fields.Date(
        related="employee_id.onboard_time",
        string="Ngày bắt đầu vào làm",
    )
    currency_id = fields.Many2one(
        "res.currency", default=lambda self: self.env.company.currency_id
    )

    _sql_constraints = [
        (
            "unique_emp_per_reward",
            "unique(reward_id, employee_id)",
            "Nhân viên này đã tồn tại trong bảng thưởng!",
        )
    ]
