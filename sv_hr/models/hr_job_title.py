from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class HrJobTitle(models.Model):
    _name = "hr.job.title"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Chức vụ"

    _sql_constraints = [("unique_name", "UNIQUE(name)", "Tên chức vụ phải là duy nhất")]

    name = fields.Char(string="Tên chức vụ", required=True)
    code = fields.Char(string="Mã")
    level_id = fields.Many2one("sv.level.job", string="Cấp bậc")
    total_employee = fields.Integer(
        compute="_compute_total_employee", string="Số lượng nhân sự"
    )
    active = fields.Boolean(string="Active", default=True, tracking=True)

    @api.model
    def get_infor_job_title(self):
        jobs = self.search([])
        return [
            {
                "id": job.id,
                "name": job.name,
                "code": job.code,
                "level_id": job.level_id.id,
                "level_name": job.level_id.code,
                "total_employee": job.total_employee,
            }
            for job in jobs
        ]

    def toggle_active(self):
        for group in self:
            emp_count = self.env["hr.employee"].search_count(
                [
                    ("job_title_id", "=", group.id),
                    ("active", "=", True),
                ]
            )
            if group.active and emp_count > 0:
                raise ValidationError(
                    _(
                        "Không thể lưu trữ Chức vụ %s vì vẫn còn %s nhân viên đang hoạt động với Chức vụ này."
                    )
                    % (group.name, emp_count)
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
            "domain": [("job_title_id", "=", self.id)],
            "context": {
                "default_job_title_id": self.id,
                "search_default_job_title_id": self.id,
                "expand": 1,
            },
            "target": "current",
        }

    def _compute_total_employee(self):
        for job_title_id in self:
            domain = [
                ("job_title_id", "=", job_title_id.id),
                ("work_status", "=", "working"),
            ]
            job_title_id.total_employee = self.env["hr.employee"].search_count(domain)


class SvLevelJob(models.Model):
    _name = "sv.level.job"
    _description = "Cấp bậc"
    _rec_name = "code"

    code = fields.Char(string="Mã cấp bậc")

    @api.constrains("code")
    def _check_unique_code_case_insensitive(self):
        for rec in self:
            if rec.code:
                domain = [("id", "!=", rec.id), ("code", "ilike", rec.code)]
                if self.search_count(domain):
                    raise ValidationError(
                        "Mã code đã tồn tại (không phân biệt hoa thường)."
                    )
