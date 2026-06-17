from odoo import fields, models, api, _
from odoo.exceptions import UserError


class SocialInsuranceMode(models.Model):
    _name = "social.insurance.mode"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Chế độ BHXH"
    _order = "from_date_uom desc, to_date_uom desc, id desc"

    name = fields.Char(string="Mã phiếu")
    employee_id = fields.Many2one("hr.employee", string="Tên nhân viên")
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    division_id = fields.Many2one(related="employee_id.division_id", string="Khối")
    department_id = fields.Many2one(
        related="employee_id.department_id", string="Phòng ban"
    )
    group_id = fields.Many2one(related="employee_id.group_id", string="Nhóm")
    job_id = fields.Many2one(related="employee_id.job_id", string="Chức danh")
    identification_id = fields.Char(
        related="employee_id.identification_id", string="Số CCCD"
    )
    day_off = fields.Char("Ngày nghỉ tuần")
    insurance_code = fields.Char(
        related="employee_id.insurance_code", string="Mã số BHXH"
    )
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
        related="employee_id.insurance_status",
    )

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
    beneficiary_group_id = fields.Many2one(
        "beneficiary.group",
        string="Nhóm hưởng",
        help="Nhóm hưởng bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    from_date_uom = fields.Date(
        string="Từ ngày",
        help="Ngày bắt đầu hưởng chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    to_date_uom = fields.Date(
        string="Đến ngày",
    )
    total_days = fields.Integer("Tổng số ngày")
    from_date = fields.Date("Từ ngày đơn vị")
    date_back_to_work = fields.Date(
        string="Ngày trở lại làm việc",
        help="Ngày nhân viên trở lại làm việc sau khi nghỉ chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    form_of_insurance = fields.Selection(
        [("empty", "Không có số tài khoản"), ("atm", "ATM")],
        string="Hình thức nhận bảo hiểm",
        help="Hình thức bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    bank_account_id = fields.Many2one(
        "res.partner.bank",
        "Số tài khoản",
    )
    bank_id = fields.Many2one(
        "res.bank", "Tên ngân hàng", related="employee_id.bank_id"
    )
    bank_user = fields.Char("Chủ tài khoản", related="employee_id.account_holder")
    hospital_type_id = fields.Many2one(
        "hospital.type",
        string="Tuyến bệnh viện",
        help="Tuyến bệnh viện nơi nhân viên đăng ký khám chữa bệnh",
    )
    disease_type_id = fields.Many2one(
        "disease.type",
        string="Tên bệnh",
        help="Tên bệnh để hưởng chế độ ốm đau, thai sản, dưỡng sức",
    )
    disease_code = fields.Char("Mã bệnh", related="disease_type_id.code")
    working_conditions = fields.Selection(
        [
            ("normal", "Bình thường"),
            ("toxic_danger", "Làm việc trong điều kiện NNĐH"),
            ("pckv", "Nơi có PCKV > 0.7"),
        ],
        string="Điều kiện làm việc",
        help="Điều kiện làm việc của nhân viên để hưởng chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    ratio_of_decline = fields.Float(
        string="Tỷ lệ suy giảm",
        help="Tỷ lệ giảm bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    appraisal_date = fields.Date("Ngày giám định")
    document_seri = fields.Char("Số serial chứng từ")
    date_of_birth = fields.Date("Ngày sinh con", tracking=True)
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
    contraception = fields.Selection(
        [("contraception", "Tránh thai"), ("sterilization", "Triệt sản")],
        string="Biện pháp tránh thai",
        help="Nhân viên có tránh thai hay không để hưởng chế độ bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp",
    )
    age_of_fetus = fields.Integer(
        string="Tuổi thai (Tuần)",
        help="Tuổi thai của nhân viên để hưởng chế độ thai sản (Tuần)",
    )
    childbirth_condition_id = fields.Many2one(
        "childbirth.condition",
        string="Điều kiện sinh con",
        help="Điều kiện sinh con của nhân viên để hưởng chế độ thai sản",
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
    adoption_date = fields.Date("Ngày nhận nuôi con")
    actual_work_day = fields.Date("Ngày đi làm thực tế")
    child_death_day = fields.Date("Ngày con chết")
    mother_death_day = fields.Date("Ngày mẹ chết")
    conclusion_day = fields.Date("Ngày kết luận")
    surrogacy = fields.Selection(
        [("no", "Không"), ("yes", "Có"), ("support", "Nhờ mang thai hộ")],
        string="Mang thai hộ",
        help="Mang thai hộ",
    )
    child_social_insurance_number = fields.Char(
        string="Mã số BHXH của con", help="Số sổ BHXH của con để hưởng chế độ thai sản"
    )
    mom_social_insurance_number = fields.Char(
        string="Mã số BHXH của mẹ", help="Số sổ BHXH của mẹ để hưởng chế độ thai sản"
    )
    child_health_insurance_card_number = fields.Char(
        string="Mã thẻ BHYT của con",
        help="Số thẻ BHYT của con để hưởng chế độ thai sản",
    )
    mom_health_insurance_card_number = fields.Char(
        string="Mã thẻ BHYT của mẹ", help="Số thẻ BHYT của mẹ để hưởng chế độ thai sản"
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
    currency_id = fields.Many2one(
        "res.currency",
        string="Loại tiền tệ",
        default=lambda self: self.env.company.currency_id.id,
    )
    resolved = fields.Char("Đợt đã giải quyết")
    resolved_date = fields.Date("Từ ngày đã giải quyết")
    reason = fields.Char("Lý do đề nghị điều chỉnh")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name"):
                seq = self.env["ir.sequence"].next_by_code(
                    "social.insurance.mode.sequence"
                )
                if seq:
                    vals["name"] = seq
                else:
                    raise UserError(
                        _("Không thể tạo mã phiếu. Vui lòng kiểm tra sequence.")
                    )
        return super().create(vals_list)
