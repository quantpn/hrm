from odoo import api, fields, models
from odoo.exceptions import ValidationError


class WelfareManagement(models.Model):
    _name = "welfare.management"
    _description = "Quản lý chế độ phúc lợi"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "effective_date desc, id desc"

    welfare_id = fields.Many2one(
        "welfare.category",
        "Tên phúc lợi",
        required=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        "Nhân viên",
    )
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    department_id = fields.Many2one(
        "hr.department", "Phòng ban/Khu vực", related="employee_id.department_id"
    )
    group_id = fields.Many2one(
        "sv.employee.group", string="Nhóm/ Chi nhánh", related="employee_id.group_id"
    )
    # level_id = fields.Many2one('hr.level', 'Cấp bậc', related='employee_id.level_id')
    level_id = fields.Many2one(related="employee_id.level_id")
    onboard_time = fields.Date("Ngày vào làm", related="employee_id.onboard_time")
    official_month = fields.Float(
        string="Thâm niên làm việc", related="employee_id.official_month"
    )
    work_status = fields.Selection(
        related="employee_id.work_status", string="Tình trạng nhân viên"
    )
    contract_type_id = fields.Many2one(
        "hr.contract.type",
        "Loại hợp đồng",
        compute="compute_contract_type",
    )
    value = fields.Monetary("Số tiền")
    currency_id = fields.Many2one(
        "res.currency", "Tiền tệ", default=lambda self: self.env.company.currency_id.id
    )
    policy = fields.Text("Chính sách phúc lợi")
    effective_date = fields.Date("Thời gian áp dụng", default=fields.Date.context_today)
    state = fields.Selection(
        [
            ("draft", "Dự thảo"),
            ("waiting", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("refused", "Từ chối"),
            ("cancel", "Hủy"),
        ],
        default="draft",
        string="Trạng thái",
        required=True,
        copy=False,
    )
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "welfare_management_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "welfare_management_user_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    @api.depends("employee_id")
    def compute_contract_type(self):
        today = fields.Date.today()
        for rec in self:
            contract_type = False
            if rec.employee_id:
                version = self.env["hr.version"].search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("contract_date_start", "<=", today),
                        "|",
                        ("contract_date_end", ">=", today),
                        ("contract_date_end", "=", False),
                    ],
                    limit=1,
                    order="contract_date_start desc",
                )
                if version:
                    contract_type = version.contract_type_id.id
            rec.contract_type_id = contract_type

    def write(self, vals):
        if "state" in vals and vals["state"] == "cancel" and self.state == "approved":
            raise ValidationError('Không được hủy phiếu "Đã phê duyệt"')
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancel"):
                raise ValidationError(
                    'Chỉ được xóa bản ghi ở trạng thái "Nháp" và "Hủy"!'
                )
        return super().unlink()
