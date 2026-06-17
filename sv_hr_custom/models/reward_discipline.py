from odoo import api, fields, models
from datetime import datetime
from odoo.exceptions import ValidationError


class RewardDiscipline(models.Model):
    _name = "reward.discipline"
    _description = "Khen thưởng, kỷ luật"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        "Mã phiếu", required=True, copy=False, readonly=True, default="New"
    )
    type = fields.Selection(
        [("reward", "Khen thưởng"), ("discipline", "Kỷ luật")],
        default="reward",
        string="Loại quyết định",
        required=True,
    )
    type_reward_id = fields.Many2one(
        "type.reward.discipline", "Hình thức", required=True
    )
    object = fields.Selection(
        [
            ("department", "Phòng ban"),
            ("division", "Khối"),
            ("branch", "Chi nhánh"),
            ("company", "Công ty"),
            ("personal", "Cá nhân"),
        ],
        default="department",
        string="Đối tượng áp dụng",
        required=True,
    )
    divide_id = fields.Many2one(
        "reward.discipline.divide",
        "Cách chia",
    )

    employee_id = fields.Many2one(
        "hr.employee",
        "Nhân viên",
    )
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    emp_job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    emp_department_id = fields.Many2one(
        "hr.department", "Phòng ban/Khu vực", related="employee_id.department_id"
    )
    emp_group_id = fields.Many2one(
        "sv.employee.group", string="Nhóm/ Chi nhánh", related="employee_id.group_id"
    )
    department_id = fields.Many2one(
        "hr.department",
        "Phòng ban",
    )
    branch_id = fields.Many2one(
        "res.company",
        "Chi nhánh",
        help="Chi nhánh hiện tại",
    )
    division = fields.Many2one(
        "sv.division",
        "Khối",
    )
    effective_date = fields.Date(
        "Ngày có hiệu lực", default=fields.Date.today, required=True
    )
    is_in_salary = fields.Boolean("Tính vào lương", default=True)
    value = fields.Monetary("Giá trị thưởng phạt")
    real_value = fields.Monetary(
        "Giá trị thực tế", compute="compute_real_value", store=True
    )
    currency_id = fields.Many2one(
        "res.currency", "Tiền tệ", default=lambda self: self.env.company.currency_id.id
    )

    hr_note = fields.Text("Ý kiến của phòng HCNS")
    ceo_note = fields.Text("Ý kiến của TGĐ")
    note = fields.Text("Chế tài (Khen thưởng/xử phạt)")
    content = fields.Text("Nội dung, lý do (Khen thưởng/xử phạt)")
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
        tracking=True,
    )
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "reward_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_reward_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    reward_file = fields.Many2many(
        "ir.attachment",
        "reward_discipline_file_rel",
        "reward_file_id",
        "attachment_id",
        "File đính kèm",
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    @api.depends("value", "type")
    def compute_real_value(self):
        for rec in self:
            if rec.type == "discipline":
                rec.real_value = -abs(rec.value)
            else:
                rec.real_value = abs(rec.value)

    @api.onchange("type")
    def onchange_type(self):
        if self.type:
            self.type_reward_id = False

    def cancel(self):
        self.write({"state": "cancel"})

    def draft(self):
        self.write({"state": "draft"})

    @api.model_create_multi
    def create(self, vals_list):
        sequence_code = "reward.discipline.sequence"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"KTKL/{current_year}/0000"
        return super().create(vals_list)

    def print_decision(self):
        template = self.env.ref("sv_hr_custom.print_reward_discipline_action")
        return template.report_action(self)

    def get_data_svn_contract(self):
        today = datetime.today()

        return {
            "name": self.name,
            "province": "Hà Nội",
            "employee": self.employee_id.name or "",
            "employee_code": self.employee_id.employee_code or "",
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "job_position": self.employee_id.job_id.name
            if self.employee_id.job_id
            else "",
            "group_id": self.employee_id.group_id.name
            if self.employee_id.group_id
            else "",
            "reason": self.content or "",
            "note": self.note or "",
        }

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

    @api.model
    def get_list_reward_discipline(self, **kwargs):
        """
        API mobile gọi để lấy chi tiết Khen thưởng/ kỷ luật.
        """
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        rec_type = kwargs.get("type")
        domain = [("state", "=", "approved")]
        if rec_type:
            domain.append(("type", "=", rec_type))
        else:
            raise ValidationError("Thiếu tham số bắt buộc: type")
        records = self.search(
            domain, offset=offset, limit=limit, order="effective_date desc"
        )
        total_count = self.search_count(domain)
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_type = self.fields_get(["type"])["type"]
        selection_type_dict = dict(field_type["selection"])
        field_object = self.fields_get(["object"])["object"]
        selection_object_dict = dict(field_object["selection"])
        result = []
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        for rec in records:
            attachments = rec.reward_file
            result_files = []
            for att in attachments:
                # att.write({'public': True})
                result_files.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "download_url": f"{base_url}/recheck/image/{att.id}",
                    }
                )
            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "type": rec.type if rec.type else "",
                    "label_type": selection_type_dict.get(rec.type, ""),
                    "type_reward_id": rec.type_reward_id.id
                    if rec.type_reward_id
                    else 0,
                    "type_reward_name": rec.type_reward_id.name
                    if rec.type_reward_id
                    else "",
                    "object": rec.object if rec.object else "",
                    "label_object": selection_object_dict.get(rec.object, ""),
                    "divide_id": rec.divide_id.id if rec.divide_id else 0,
                    "divide_name": rec.divide_id.name if rec.divide_id else "",
                    "department_id": rec.department_id.id if rec.department_id else 0,
                    "department_name": rec.department_id.name
                    if rec.department_id
                    else "",
                    "division": rec.division.id if rec.division else 0,
                    "division_name": rec.division.name if rec.division else "",
                    "branch_id": rec.branch_id.id if rec.branch_id else 0,
                    "branch_name": rec.branch_id.name if rec.branch_id else "",
                    "employee_id": rec.employee_id.id if rec.employee_id else 0,
                    "employee_name": rec.employee_id.name if rec.employee_id else "",
                    "emp_job_id": rec.emp_job_id.id if rec.emp_job_id else 0,
                    "emp_job_name": rec.emp_job_id.name if rec.emp_job_id else "",
                    "emp_group_id": rec.emp_group_id.id if rec.emp_group_id else 0,
                    "emp_group_name": rec.emp_group_id.name if rec.emp_group_id else "",
                    "emp_department_id": rec.emp_department_id.id
                    if rec.emp_department_id
                    else 0,
                    "emp_department_name": rec.emp_department_id.name
                    if rec.emp_department_id
                    else "",
                    "effective_date": rec.effective_date if rec.effective_date else "",
                    "value": rec.value if rec.value else 0.0,
                    "content": rec.content if rec.content else "",
                }
            )
        return {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result,
        }

    @api.model
    def get_reward_discipline_details(self, **kwargs):
        """
        API mobile gọi để lấy chi tiết Khen thưởng/ kỷ luật.
        """
        rec_id = kwargs.get("id", 0)
        if not rec_id:
            raise ValidationError("Thiếu ID Khen thưởng/ kỷ luật.")
        records = self.browse(rec_id)
        if not records.exists():
            raise ValidationError(
                f"Không tìm thấy bản ghi Khen thưởng/ kỷ luật với ID: {rec_id}."
            )

        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_type = self.fields_get(["type"])["type"]
        selection_type_dict = dict(field_type["selection"])
        field_object = self.fields_get(["object"])["object"]
        selection_object_dict = dict(field_object["selection"])
        result = []
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        for rec in records:
            attachments = rec.reward_file
            result_files = []
            for att in attachments:
                # att.write({'public': True})
                result_files.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "download_url": f"{base_url}/recheck/image/{att.id}",
                    }
                )
            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "type": rec.type if rec.type else "",
                    "label_type": selection_type_dict.get(rec.type, ""),
                    "type_reward_id": rec.type_reward_id.id
                    if rec.type_reward_id
                    else 0,
                    "type_reward_name": rec.type_reward_id.name
                    if rec.type_reward_id
                    else "",
                    "object": rec.object if rec.object else "",
                    "label_object": selection_object_dict.get(rec.object, ""),
                    "divide_id": rec.divide_id.id if rec.divide_id else 0,
                    "divide_name": rec.divide_id.name if rec.divide_id else "",
                    "department_id": rec.department_id.id if rec.department_id else 0,
                    "department_name": rec.department_id.name
                    if rec.department_id
                    else "",
                    "division": rec.division.id if rec.division else 0,
                    "division_name": rec.division.name if rec.division else "",
                    "branch_id": rec.branch_id.id if rec.branch_id else 0,
                    "branch_name": rec.branch_id.name if rec.branch_id else "",
                    "employee_id": rec.employee_id.id if rec.employee_id else 0,
                    "employee_name": rec.employee_id.name if rec.employee_id else "",
                    "emp_job_id": rec.emp_job_id.id if rec.emp_job_id else 0,
                    "emp_job_name": rec.emp_job_id.name if rec.emp_job_id else "",
                    "emp_group_id": rec.emp_group_id.id if rec.emp_group_id else 0,
                    "emp_group_name": rec.emp_group_id.name if rec.emp_group_id else "",
                    "emp_department_id": rec.emp_department_id.id
                    if rec.emp_department_id
                    else 0,
                    "emp_department_name": rec.emp_department_id.name
                    if rec.emp_department_id
                    else "",
                    "effective_date": rec.effective_date if rec.effective_date else "",
                    "is_in_salary": rec.is_in_salary if rec.is_in_salary else False,
                    "value": rec.value if rec.value else 0.0,
                    "content": rec.content if rec.content else "",
                    "files": result_files,
                    "note": rec.note if rec.note else "",
                    "hr_note": rec.hr_note if rec.hr_note else "",
                    "ceo_note": rec.ceo_note if rec.ceo_note else "",
                    "reject_reason": rec.reject_reason if rec.reject_reason else "",
                }
            )
        return {"records": result}
