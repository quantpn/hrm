from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class HrJob(models.Model):
    _inherit = "hr.job"

    position_code = fields.Char(string="Mã")
    group_id = fields.Many2one("sv.employee.group", string="Nhóm")
    color = fields.Integer(string="Màu sắc")
    planned_headcount = fields.Integer(string="Định biên nhân sự", tracking=True)
    job_title_id = fields.Many2one("hr.job.title", string="Chức vụ")
    division_id = fields.Many2one(related="department_id.division_id", string="Khối")
    job_description = fields.Text(string="Mô tả công việc")
    skill = fields.Text(string="Kỹ năng, kinh nghiệm, bằng cấp")
    bonus = fields.Text(string="Phúc lợi, đãi ngộ")
    information_other = fields.Text(string="Thông tin khác")
    employee_work_type = fields.Selection(
        [("offline", "Offline"), ("online", "Online")],
        default="offline",
        string="Loại nhân viên",
    )
    total_employee = fields.Integer(
        compute="_compute_total_employee", string="Số lượng nhân sự"
    )
    is_regional_director = fields.Boolean(
        "Giám đốc khu vực",
        help="Đánh dấu nếu đây là vị trí giám đốc khu vực, để có thể lọc trong báo cáo nhân sự.",
    )
    is_regional_director_two = fields.Boolean(
        "Giám đốc khu vực 2",
        help="Đánh dấu nếu đây là vị trí giám đốc khu vực 2, để có thể lọc trong báo cáo nhân sự.",
    )
    is_full_work = fields.Boolean(
        "Chức danh full công",
        help="Đánh dấu nếu vị trí này cần chấm công đầy đủ. Hệ thống tự động sinh công",
    )
    allow_gps_attendance = fields.Boolean(
        "Cho phép chấm công GPS",
        help="Đánh dấu nếu vị trí này được phép chấm công bằng GPS.",
    )
    no_staffing = fields.Boolean("Không tính định biên", default=False)
    sequence = fields.Integer(string="Thứ tự chức danh", default=10)
    parent_id = fields.Many2one("hr.job", string="Quản lý trực tiếp")
    sup_supervisor_id = fields.Many2one("hr.job", string="Quản lý cấp trên")
    resource_calendar_ids = fields.Many2many(
        "resource.calendar",
        "job_resource_calendar_rel",
        "job_id",
        "calendar_id",
        string="Ca làm việc áp dụng",
        help="Chọn các ca làm việc áp dụng cho chức danh này.",
    )

    def toggle_active(self):
        for each in self:
            emp_count = self.env["hr.employee"].search_count(
                [
                    ("job_id", "=", each.id),
                    ("active", "=", True),
                ]
            )
            if each.active and emp_count > 0:
                raise ValidationError(
                    _(
                        "Không thể lưu trữ chức danh %s vì vẫn còn %s nhân viên đang hoạt động với chức danh này."
                    )
                    % (each.name, emp_count)
                )
        return super().toggle_active()

    def action_employee_from_job(self):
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
            "view_mode": "list,kanban,form",
            "views": [(False, "list"), (False, "kanban"), (False, "form")],
            "search_view_id": [search_view_id, "search"],
            "domain": [("job_id", "=", self.id)],
            "context": {
                "default_job_id": self.id,
                "search_default_job_id": self.id,
                "expand": 1,
            },
            "target": "current",
        }

    def _compute_total_employee(self):
        for job_id in self:
            domain = [("job_id", "=", job_id.id), ("work_status", "=", "working")]
            job_id.total_employee = self.env["hr.employee"].search_count(domain)

    @api.model
    def get_infor_job(self):
        jobs = self.search([])
        return [{"id": job.id, "name": job.name} for job in jobs]
