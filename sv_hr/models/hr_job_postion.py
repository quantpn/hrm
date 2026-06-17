from odoo import fields, models, _


class HrJobPosition(models.Model):
    _name = "hr.job.position"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Job Position"

    name = fields.Char(string="Name Position", required=True)
    position_code = fields.Char(string="Position Code")
    company_id = fields.Many2one("res.company", string="Công ty")
    division_id = fields.Many2one("sv.division", string="Khối")
    department_id = fields.Many2one("hr.department", string="Department")
    group_id = fields.Many2one("sv.employee.group", string="Nhóm")
    color = fields.Integer(string="Màu sắc")
    planned_headcount = fields.Integer(string="Định biên nhân sự")

    job_description = fields.Text(string="Mô tả công việc")
    skill = fields.Text(string="Kỹ năng, kinh nghiệm, bằng cấp")
    bonus = fields.Text(string="Phúc lợi, đãi ngộ")
    information_other = fields.Text(string="Thông tin khác")
    employee_work_type = fields.Selection(
        [("offline", "Offline"), ("online", "Online")],
        default="offline",
        string="Employee work type",
    )
    total_employee = fields.Integer(compute="_compute_total_employee")

    def action_employee_from_job_position(self):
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
            "view_mode": "kanban,list,form",
            "views": [(False, "kanban"), (False, "list"), (False, "form")],
            "search_view_id": [search_view_id, "search"],
            "domain": [("job_position_id", "=", self.id)],  # Lọc theo nhóm
            "context": {
                "default_job_position_id": self.id,
                "search_default_job_position_id": self.id,
                "expand": 1,
            },
            "target": "current",
        }

    def _compute_total_employee(self):
        for job_position in self:
            domain = [
                ("job_position_id", "=", job_position.id),
                ("work_status", "=", "working"),
            ]
            job_position.total_employee = self.env["hr.employee"].search_count(domain)
