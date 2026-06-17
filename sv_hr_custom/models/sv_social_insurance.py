from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError


class SvSocialInsurance(models.Model):
    _name = "sv.social.insurance"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Bảo hiểm xã hội"
    _sql_constraints = [
        (
            "check_adjust_dates",
            "CHECK (adjust_end_date >= adjust_start_date)",
            "Ngày điều chỉnh chưa hợp lệ: Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.",
        ),
        (
            "check_unique_insurance",
            "UNIQUE (employee_id, insurance_join_date, insurance_type)",
            "Nhân viên đã có mã số bảo hiểm xã hội này với ngày tham gia bảo hiểm tương ứng.",
        ),
    ]
    _order = "insurance_join_date desc, id desc"

    name = fields.Char(string="Mã phiếu", copy=False)
    employee_id = fields.Many2one("hr.employee", string="Tên nhân viên", tracking=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    division_id = fields.Many2one(related="employee_id.division_id", string="Khối")
    department_id = fields.Many2one(
        related="employee_id.department_id", string="Phòng ban"
    )
    group_id = fields.Many2one(related="employee_id.group_id", string="Nhóm")
    job_id = fields.Many2one(related="employee_id.job_id", string="Chức danh")
    insurance_code = fields.Char(string="Mã số BHXH", tracking=True)
    identification_id = fields.Char(
        related="employee_id.identification_id", string="Số CCCD", tracking=True
    )
    insurance_type = fields.Selection(
        [("bhxh", "BHXH"), ("bhyt", "BHYT"), ("bhtn", "BHTN")],
        string="Loại bảo hiểm",
        required=True,
        default="bhxh",
        tracking=True,
    )

    proposal_type = fields.Selection(
        [("new_arising", "Phát sinh mới"), ("adjust", "Điều chỉnh")],
        string="Loại đề nghị",
        required=True,
        default="new_arising",
        tracking=True,
    )

    regime_type = fields.Selection(
        [
            ("sick_leave", "Ốm đau"),
            ("maternity", "Thai sản"),
            ("recovery", "Dưỡng sức"),
        ],
        string="Loại chế độ",
        required=True,
        default="sick_leave",
        tracking=True,
    )
    benefit_group = fields.Char(
        string="Nhóm hưởng"
    )  # Vì bạn có: 01/02/03/t1/t2..., nên để Char là hợp lý
    adjust_start_date = fields.Date(
        string="Ngày bắt đầu điều chỉnh",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    adjust_end_date = fields.Date(
        string="Ngày kết thúc điều chỉnh",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    date_start = fields.Date(string="Từ ngày", tracking=True)
    date_end = fields.Date(string="Đến ngày", tracking=True)
    total_days = fields.Integer(
        string="Tổng số ngày", compute="_compute_total_days", store=True
    )

    is_official_employee = fields.Boolean(string="Nhân viên chính thức", tracking=True)
    has_seniority_over_12_months = fields.Boolean(
        string="Thâm niên trên (vd: 12 tháng)", tracking=True
    )
    has_valid_bhxh_salary_range = fields.Boolean(
        string="Mức lương tối thiểu/tối đa đóng BHXH (vd: 10.000.000 VND)",
        tracking=True,
    )
    insurance_leave_type = fields.Selection(
        [
            ("maternity", "Nghỉ thai sản"),
            ("post_maternity_rest", "Nghỉ dưỡng sức sau thai sản"),
        ],
        string="Chế độ nghỉ BHXH",
        tracking=True,
    )
    area_code = fields.Selection(
        [
            ("1", "Vùng 1"),
            ("2", "Vùng 2"),
            ("3", "Vùng 3"),
            ("4", "Vùng 4"),
        ],
        string="Mã vùng lương tối thiểu",
        tracking=True,
    )
    zip_code = fields.Selection(
        [
            ("1", "Vùng 1"),
            ("2", "Vùng 2"),
            ("3", "Vùng 3"),
            ("4", "Vùng 4"),
        ],
        string="Mã vùng sinh sống",
        default="1",
        tracking=True,
    )
    insurance_join_date = fields.Date(
        string="Ngày bắt đầu tham gia bảo hiểm", tracking=True
    )
    registered_hospital_id = fields.Many2one(
        "hospital.category", string="Nơi đăng ký khám chữa bệnh"
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Loại tiền tệ",
        default=lambda self: self.env.company.currency_id.id,
        required=True,
    )
    insurance_salary = fields.Monetary(
        string="Mức lương đóng bảo hiểm",
        compute="compute_insurance_salary",
        store=True,
        readonly=False,
        currency_field="currency_id",
    )
    salary_coefficient = fields.Float("Tiền lương/ Hệ số lương")
    work_allowance = fields.Monetary(
        "Phụ cấp công việc",
    )
    salary_allowance = fields.Monetary(
        "Phụ cấp công việc",
    )
    additional_allowance = fields.Monetary(
        "Phụ cấp công việc",
    )
    tnvk_percentage = fields.Float("Phụ cấp TNVK (%)")
    accident_percentage = fields.Float("Phụ cấp TN nghề (%)")

    insurance_status = fields.Selection(
        [
            ("paying", "Đang tham gia"),
            ("not_participated", "Chưa tham gia"),
            ("maternity_leave", "Nghỉ thai sản"),
            ("sick_leave", "Nghỉ ốm"),
            ("on_policy_leave", "Nghỉ KL"),
            ("quit", "Nghỉ hẳn"),
        ],
        string="Trạng thái bảo hiểm",
        tracking=True,
    )
    return_status = fields.Selection(
        [
            ("not_returned", "Chưa trả"),
            ("returned", "Đã trả"),
        ],
        string="Trạng thái trả sổ",
    )
    return_date = fields.Date(string="Ngày trả")
    return_file = fields.Binary(string="Đính kèm file")
    insurance_rate = fields.Float(
        string="Tỉ lệ đóng bảo hiểm",
        help="Tỉ lệ đóng bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )

    minimun_wage_area_code = fields.Char(
        string="Mã vùng lương tối thiểu",
        help="Mã vùng lương tối thiểu theo quy định của nhà nước",
    )
    hospital = fields.Char(
        string="Bệnh viện", help="Tên bệnh viện nơi nhân viên đăng ký khám chữa bệnh"
    )
    hospital_code = fields.Char(
        string="Mã bệnh viện",
        help="Mã bệnh viện nơi nhân viên đăng ký khám chữa bệnh",
        related="registered_hospital_id.code",
    )
    province_code = fields.Char(
        string="Mã tỉnh bệnh viện",
        help="Mã tỉnh bệnh viện nơi nhân viên đăng ký khám chữa bệnh",
        related="registered_hospital_id.province_code",
    )
    household_code = fields.Char(
        string="Mã hộ gia đình", help="Mã hộ khẩu của nhân viên"
    )
    household_book = fields.Boolean(
        string="Sổ hộ khẩu", help="Nhân viên đã có sổ hộ khẩu ?"
    )

    # Chế độ bảo hiểm
    type_of_proposal = fields.Selection(
        [("new_arise", "Phát sinh mới"), ("adjust", "Điều chỉnh")],
        string="Loại đề nghị",
        help="Loại đề nghị bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    type_mode = fields.Selection(
        [
            ("sick_leave", "Ốm đau"),
            ("maternity", "Thai sản"),
            ("recovery", "Dưỡng sức"),
        ],
        string="Loại chế độ",
        help="Loại chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    childbirth_condition_id = fields.Many2one(
        "childbirth.condition",
        string="Điều kiện sinh con",
        help="Điều kiện sinh con của nhân viên để hưởng chế độ thai sản",
    )
    from_date_uom = fields.Date(
        string="Từ ngày",
        help="Ngày bắt đầu hưởng chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    date_back_to_work = fields.Date(
        string="Ngày trở lại làm việc",
        help="Ngày nhân viên trở lại làm việc sau khi nghỉ chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    form_of_insurance = fields.Selection(
        [("empty", "Không có số tài khoản"), ("atm", "ATM")],
        string="Hình thức nhận bảo hiểm",
        help="Hình thức bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    ratio_of_decline = fields.Float(
        string="Tỷ lệ suy giảm",
        help="Tỷ lệ giảm bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    beneficiary_group_id = fields.Many2one(
        "beneficiary.group",
        string="Nhóm hưởng",
        help="Nhóm hưởng bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    disease_type_id = fields.Many2one(
        "disease.type",
        string="Loại bệnh",
        help="Loại bệnh để hưởng chế độ ốm đau, thai sản, dưỡng sức",
    )
    hospital_type_id = fields.Many2one(
        "hospital.type",
        string="Tuyến bệnh viện",
        help="Tuyến bệnh viện nơi nhân viên đăng ký khám chữa bệnh",
    )
    desease_name = fields.Char(
        string="Tên bệnh", help="Tên bệnh để hưởng chế độ ốm đau, thai sản, dưỡng sức"
    )
    leave_start_date = fields.Date(
        string="Ngày bắt đầu nghỉ",
        help="Ngày bắt đầu nghỉ chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    leave_end_date = fields.Date(
        string="Ngày kết thúc nghỉ",
        help="Ngày kết thúc nghỉ chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    sum_leave_days = fields.Integer(
        string="Tổng số ngày nghỉ",
        compute="_compute_total_leave_days",
        store=True,
        help="Tổng số ngày nghỉ chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    working_conditions = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("toxic_danger", "Làm việc trong điều kiện NNĐH"),
            ("pckv", "Nơi có PCKV > 0.7"),
        ],
        string="Điều kiện làm việc",
        help="Điều kiện làm việc của nhân viên để hưởng chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    contraception = fields.Selection(
        [("contraception", "Tránh thai"), ("sterilization", "Triệt sản")],
        string="Biện pháp tránh thai",
        help="Nhân viên có tránh thai hay không để hưởng chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    age_of_fetus = fields.Integer(
        string="Tuổi thai (Tuần)",
        help="Tuổi thai của nhân viên để hưởng chế độ thai sản (Tuần)",
    )
    number_of_children = fields.Integer(
        string="Số con", help="Số con của nhân viên để hưởng chế độ thai sản"
    )
    num_stillborn_or_child_death = fields.Integer(
        string="Số con chết lưu/sơ sinh",
        help="Số con chết lưu/sơ sinh của nhân viên để hưởng chế độ thai sản",
    )
    pregnancy_check_condition = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("complicated", "Thai kỳ có biến chứng"),
            ("far_medical", "Xa cơ sở y tế"),
        ],
        string="Điều kiện thai kỳ",
        help="Điều kiện thai kỳ của nhân viên để hưởng chế độ thai sản",
    )
    maternity_leave = fields.Selection(
        [
            ("non_maternity", "Không nghỉ dưỡng thai"),
            ("maternity", "Có nghỉ dưỡng thai"),
        ],
        string="Nghỉ thai sản",
        help="Nghỉ thai sản",
    )
    paternity_leave_for_childcare = fields.Selection(
        [("no", "Không nghỉ"), ("yes", "Có nghỉ")],
        string="Cha nghỉ chăm sóc con",
        help="Nghỉ chăm sóc con",
    )
    surrogacy = fields.Selection(
        [("no", "Không"), ("yes", "Có"), ("support", "Nhờ mang thai hộ")],
        string="Mang thai hộ",
        help="Mang thai hộ",
    )
    child_social_insurance_number = fields.Char(
        string="Số sổ BHXH con", help="Số sổ BHXH của con để hưởng chế độ thai sản"
    )
    mom_social_insurance_number = fields.Char(
        string="Số sổ BHXH mẹ", help="Số sổ BHXH của mẹ để hưởng chế độ thai sản"
    )
    child_health_insurance_card_number = fields.Char(
        string="Số thẻ BHYT con", help="Số thẻ BHYT của con để hưởng chế độ thai sản"
    )
    mom_health_insurance_card_number = fields.Char(
        string="Số thẻ BHYT mẹ", help="Số thẻ BHYT của mẹ để hưởng chế độ thai sản"
    )
    mother_national_id_number = fields.Char(
        string="Số CCCD mẹ", help="Số CCCD của mẹ để hưởng chế độ thai sản"
    )
    medical_assessment_fee = fields.Monetary(
        string="Phí giám định y khoa",
        currency_field="currency_id",
        help="Phí giám định y khoa để hưởng chế độ ốm đau, thai sản, dưỡng sức",
    )
    caregiver_social_insurance_number = fields.Char(
        string="Số sổ BHXH người chăm sóc",
        help="Số sổ BHXH của người chăm sóc để hưởng chế độ ốm đau, thai sản, dưỡng sức",
    )
    surgery_or_gestation_below_32_weeks = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("abnormal", "Sinh con phải phẫu thuật hoặc dưới 32 tuần"),
        ],
        string="Phẫu thuật/sinh non dưới 32 tuần",
    )
    state = fields.Selection(
        [("open", "Đang chạy"), ("close", "Đóng")],
        default="open",
        string="Trạng thái phiếu",
    )
    adjustment_type = fields.Selection(
        [
            ("increase_labor", "Tăng lao động"),
            ("increase_salary", "Tăng mức lương"),
            ("decrease_labor", "Giảm lao động"),
            ("decrease_salary", "Giảm mức lương"),
            ("other", "Khác"),
        ],
        string="Loại khai báo",
        tracking=True,
    )
    plan_id = fields.Many2one(
        "social.insurance.plan",
        "Phương án",
        domain="[('adjustment_type', '=', adjustment_type)]",
        tracking=True,
    )
    has_book = fields.Selection(
        [
            ("yes", "Có"),
            ("no", "Không"),
        ],
        string="Đã có sổ",
        tracking=True,
    )
    date_of_death = fields.Date("Ngày mất", tracking=True)

    @api.onchange("employee_id")
    def onchange_employee_id(self):
        for rec in self:
            if rec.employee_id:
                rec.insurance_code = rec.employee_id.insurance_code
                rec.insurance_join_date = rec.employee_id.insurance_join_date

    @api.onchange("adjustment_type")
    def onchange_adjustment_type(self):
        if self.adjustment_type:
            self.plan_id = False

    def close_all(self):
        for rec in self:
            if rec.state == "open":
                rec.state = "close"

    def create_insurance_mode(self):
        self.ensure_one()
        return {
            "name": "Chế độ BHXH",
            "type": "ir.actions.act_window",
            "res_model": "social.insurance.mode",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_employee_id": self.employee_id.id,
                "default_insurance_code": self.insurance_code,
                "default_insurance_status": self.insurance_status,
            },
        }

    @api.depends("employee_id")
    def compute_insurance_salary(self):
        today = fields.Date.today()
        for rec in self:
            rec.insurance_salary = 0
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
                    rec.insurance_salary = version.wage

    @api.depends("leave_start_date", "leave_end_date")
    def _compute_total_leave_days(self):
        for record in self:
            if record.leave_start_date and record.leave_end_date:
                record.sum_leave_days = (
                    record.leave_end_date - record.leave_start_date
                ).days + 1
            else:
                record.sum_leave_days = 0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name"):
                seq = self.env["ir.sequence"].next_by_code(
                    "sv.social.insurance.sequence"
                )
                if seq:
                    vals["name"] = seq
                else:
                    raise UserError(
                        _("Không thể tạo mã phiếu. Vui lòng kiểm tra sequence.")
                    )
        return super().create(vals_list)

    @api.depends("adjust_start_date", "adjust_end_date")
    def _compute_total_days(self):
        for record in self:
            if record.adjust_start_date and record.adjust_end_date:
                record.total_days = (
                    record.adjust_end_date - record.adjust_start_date
                ).days + 1  # tính cả ngày bắt đầu
            else:
                record.total_days = 0

    def print_report(self):
        raise ValidationError("Chưa có chức năng này")

    def print_decisions(self):
        raise ValidationError("Chưa có chức năng này")

    def update_info_to_employee(self):
        self.ensure_one()
        if (
            self.adjustment_type not in ["increase_labor", "decrease_labor"]
            or not self.employee_id
        ):
            return
        if self.adjustment_type == "increase_labor":
            self.employee_id.sv_social_insurance_id = self.id
            self.employee_id.insurance_status = self.insurance_status
        if self.adjustment_type == "decrease_labor":
            self.employee_id.insurance_status = self.insurance_status
        return

    def update_emp_all(self):
        unique_emp = []
        for rec in self:
            if rec.employee_id in unique_emp:
                raise UserError(
                    _("Không thể update cùng lúc 2 bảo hiểm của một nhân viên")
                )
            unique_emp.append(rec.employee_id)

        for rec in self:
            rec.update_info_to_employee()

    @api.constrains("employee_id", "insurance_code", "insurance_status")
    def _check_unique_insurance_record(self):
        for rec in self:
            if not rec.employee_id:
                continue
            domain = [
                ("employee_id", "=", rec.employee_id.id),
                ("insurance_code", "=", rec.insurance_code),
                ("insurance_status", "=", rec.insurance_status),
            ]
            count = self.search_count(domain)
            if count > 1:
                raise ValidationError(
                    _(
                        "Bản ghi bị trùng lặp! Nhân viên %s đã có một phiếu bảo hiểm với mã %s và trạng thái tương tự trong hệ thống."
                    )
                    % (rec.employee_id.name, rec.insurance_code)
                )


class SvSocialInsuranceAttachment(models.Model):
    _name = "sv.social.insurance.attachment"
    _description = "Thông tin trả tờ rơi"
    _rec_name = "sv_social_insurance_attachment_code"
    _order = "date desc, id desc"

    sv_social_insurance_attachment_code = fields.Char("Số chứng từ")
    employee_id = fields.Many2one("hr.employee", string="Nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    insurance_code = fields.Char(related="employee_id.insurance_code", store=True)
    insurance_join_date = fields.Date(
        related="employee_id.insurance_join_date",
        string="Ngày bắt đầu tham gia bảo hiểm",
        store=True,
    )
    registered_hospital_id = fields.Many2one(
        "hospital.category",
        related="employee_id.registered_hospital_id",
        string="Nơi đăng ký khám chữa bệnh",
        store=True,
    )

    date = fields.Date(
        string="Ngày trả", required=True, default=fields.Date.context_today
    )
    file_attached = fields.Binary(string="Thông tin bàn giao", required=True)
    filename = fields.Char()
    note = fields.Text(string="Ghi chú")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name"):
                seq = self.env["ir.sequence"].next_by_code(
                    "sv.social.insurance.sequence.attachment"
                )
                if seq:
                    vals["sv_social_insurance_attachment_code"] = seq
                else:
                    raise UserError(
                        _("Không thể tạo mã phiếu. Vui lòng kiểm tra sequence.")
                    )
        return super().create(vals_list)
