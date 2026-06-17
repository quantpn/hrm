from odoo import fields, models, api
from datetime import datetime


class KpiCompleteRate(models.Model):
    _name = "kpi.complete.rate"
    _description = "Tỷ lệ hoàn thành KPI"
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
        "kpi.complete.rate.line",
        "kpi_complete_rate_id",
        string="Chi tiết tỷ lệ hoàn thành KPI",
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


class KpiCompleteRateLine(models.Model):
    _name = "kpi.complete.rate.line"
    _description = "Chi tiết tỷ lệ hoàn thành KPI"

    _sql_constraints = [
        (
            "unique_employee_per_kpi_rate",
            "unique(kpi_complete_rate_id, employee_id)",
            "Mỗi nhân viên chỉ được khai báo một lần trong bảng tỷ lệ hoàn thành KPI này!",
        )
    ]

    kpi_complete_rate_id = fields.Many2one(
        "kpi.complete.rate", "Tỷ lệ hoàn thành KPI", required=True
    )
    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", readonly=True
    )
    kpi_rate = fields.Float(
        "Tỷ lệ hoàn thành KPIs (%)",
    )
    department_id = fields.Many2one(
        related="employee_id.department_id", string="Phòng ban"
    )
    division_id = fields.Many2one(
        related="employee_id.division_id",
    )
    group_id = fields.Many2one(
        related="employee_id.group_id",
        string="Nhóm/Chi nhánh",
    )
    area_category_id = fields.Many2one(
        related="employee_id.area_category_id",
    )
    job_id = fields.Many2one(related="employee_id.job_id", string="Chức danh")
    job_title_id = fields.Many2one(related="employee_id.job_title_id", string="Chức vụ")
