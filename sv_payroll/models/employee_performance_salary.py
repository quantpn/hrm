from odoo import fields, models, api
from datetime import date


class EmployeePerformanceSalary(models.Model):
    _name = "employee.performance.salary"
    _description = "Bảng lương hiệu suất nhân viên"

    name = fields.Char(string="Tên", required=True)
    line_ids = fields.One2many(
        "employee.performance.salary.line",
        "performance_salary_id",
        string="Chi tiết lương hiệu suất nhân viên",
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


class EmployeePerformanceSalaryLine(models.Model):
    _name = "employee.performance.salary.line"
    _description = "Chi tiết lương hiệu suất nhân viên"

    performance_salary_id = fields.Many2one(
        "employee.performance.salary", "Bảng lương hiệu suất nhân viên", required=True
    )
    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", readonly=True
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
    rank_code = fields.Char("Mã rank", required=True)
    date_from = fields.Date("Từ ngày", required=True)
    date_to = fields.Date("Đến ngày", required=True)
    performance_salary = fields.Monetary("Số tiền lương hiệu suất", required=True)
    currency_id = fields.Many2one(
        "res.currency", "Tiền tệ", default=lambda self: self.env.company.currency_id
    )

    @api.model
    def get_kpi_salary(self, employee_id, kpi_rate, target_month, target_year):
        """
        employee_id: ID nhân viên
        kpi_rate: tỷ lệ KPI dạng 0.85
        target_month, target_year: tháng/năm cần xác định lương KPI
        """
        # B1: Tìm rank phù hợp
        Rank = self.env["salary.rank.category"]
        ranks = Rank.search([], order="min_rate asc")

        matched_rank = None
        for r in ranks:
            # rank không giới hạn max_rate → chỉ so sánh min_rate
            if r.max_rate in (False, None):
                if kpi_rate >= r.min_rate:
                    matched_rank = r
            else:
                if r.min_rate <= kpi_rate < r.max_rate:
                    matched_rank = r

        if not matched_rank:
            return 0  # không tìm thấy rank nào phù hợp

        # B2: lấy ngày cuối tháng để check thời hạn hiệu lực
        from calendar import monthrange

        last_day = date(
            target_year, target_month, monthrange(target_year, target_month)[1]
        )

        # B3: Tìm dòng salary performance đúng rank & thời gian
        line = self.search(
            [
                ("employee_id", "=", employee_id),
                ("rank_code", "=", matched_rank.code),
                ("date_from", "<=", last_day),
                ("date_to", ">=", last_day),
            ],
            limit=1,
        )

        return line.performance_salary if line else 0
