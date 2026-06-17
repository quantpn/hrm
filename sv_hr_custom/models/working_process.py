from odoo import fields, models, api
from odoo.exceptions import ValidationError


class WorkingProcess(models.Model):
    _name = "working.process"
    _description = "Quá trình làm việc"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "effective_date, id desc"

    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    name = fields.Char("Số chứng từ")
    type = fields.Selection(
        [
            ("appoint", "Bổ nhiệm"),
            ("concurrent", "Kiêm nhiệm"),
            ("adjust_salary", "ĐC lương"),
            ("assignment", "Phân công CV"),
            ("adjust", "Điều chuyển"),
            ("released", "Miễn nhiệm"),
            ("removal", "Bãi nhiệm"),
        ],
        string="Loại quyết định",
    )
    content = fields.Char("Nội dung (Lý do)")
    effective_date = fields.Date("Ngày có hiệu lực", default=fields.Date.today)
    start_date = fields.Date("Thời gian bắt đầu thử thách")
    end_date = fields.Date("Thời gian kết thúc thử thách")
    result = fields.Selection(
        [("pass", "Đạt"), ("not_pass", "Không đạt")],
        default="pass",
        string="Kết quả đánh giá",
    )
    proposer_id = fields.Many2one("hr.employee", "Người đề xuất")
    proposer_date = fields.Date("Ngày đề xuất")
    cur_position_id = fields.Many2one(
        "hr.job", "Chức danh ban đầu", help="Chức danh ban đầu"
    )
    job_id = fields.Many2one(
        "hr.job",
        "Chức danh",
        help="Chức danh đề xuất",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )
    transfer_id = fields.Many2one("staff.transfer", "Tờ trình")
    position_ids = fields.Many2many(
        "hr.job",
        "working_process_hr_job_rel",
        "process_id",
        "job_id",
        string="Chức danh kiêm nhiệm",
    )
    area_category_id = fields.Many2one(
        "area.category",
        string="Khu vực",
        store=True,
        readonly=False,
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
    )
    division_id = fields.Many2one(
        "sv.division",
        string="Khối",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )
    department_id = fields.Many2one(
        "hr.department",
        string="Phòng ban",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )
    group_id = fields.Many2one(
        "sv.employee.group",
        string="Nhóm",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )
    level_id = fields.Many2one(
        "sv.level.job",
        string="Cấp bậc",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )
    expiration_date = fields.Date(
        "Ngày hết hiệu lực",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )
    work_assignment = fields.Char(
        "Phân công công việc",
        compute="compute_employee_infor",
        inverse="_inverse_employee_infor",
        store=True,
        readonly=False,
    )

    def _inverse_employee_infor(self):
        pass

    @api.depends("transfer_id", "employee_id")
    def compute_employee_infor(self):
        for rec in self:
            if rec.transfer_id:
                rec.area_category_id = rec.transfer_id.area_category_id.id
                rec.division_id = rec.transfer_id.division.id
                rec.department_id = rec.transfer_id.department_id.id
                rec.group_id = rec.transfer_id.group_id.id
                rec.level_id = rec.transfer_id.level_id.id
                rec.expiration_date = rec.transfer_id.expiration_date
                rec.work_assignment = rec.transfer_id.work_assignment

            if not rec.transfer_id and rec.employee_id:
                rec.area_category_id = rec.employee_id.area_category_id.id
                rec.division_id = rec.employee_id.division_id.id
                rec.department_id = rec.employee_id.department_id.id
                rec.group_id = rec.employee_id.group_id.id
                rec.level_id = rec.employee_id.level_id.id
                rec.job_id = rec.employee_id.job_id.id

    def unlink(self):
        if not self.env.user.has_group("base.group_system"):
            raise ValidationError("Bạn không có quyền xóa bản ghi!")
        return super().unlink()
