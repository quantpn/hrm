from odoo import fields, models, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Domain
from dateutil.relativedelta import relativedelta
import datetime

import unicodedata
import logging

_logger = logging.getLogger(__name__)


class HrEmployee(models.Model):
    _inherit = "hr.employee"
    _order = "level_order, group_id, department_id, name"

    level_order = fields.Integer(
        string="Thứ tự cấp bậc", compute="_compute_level_order", store=True
    )
    activity_ids = fields.One2many(
        groups="base.group_user",
    )

    @api.depends("level_id.code")
    def _compute_level_order(self):
        for rec in self:
            code = rec.level_id.code or ""
            if code.startswith("L") and code[1:].isdigit():
                rec.level_order = int(code[1:])
            else:
                rec.level_order = 999

    group_id = fields.Many2one("sv.employee.group", string="Group")
    insurance_area_id = fields.Many2one(
        related="group_id.insurance_area_id", string="Vùng đóng BHXH", store=True
    )
    available_group_ids = fields.Many2many(
        "sv.employee.group", compute="_compute_available_group_ids"
    )
    employee_code = fields.Char(
        string="Employee Code",
        copy=False,
    )
    old_employee_code = fields.Char(string="Old Employee Code", copy=False)
    profile_employee = fields.Selection(
        [("full", "Complete"), ("lacking", "Incomplete")], string="Employee Profile"
    )
    onboard_time = fields.Date(string="Onboarding Date", tracking=True)
    offboard_time = fields.Date(string="Ngày thôi việc")
    official_contract_date = fields.Date(
        string="Ngày tiếp nhận chính thức", tracking=True
    )
    date_now = fields.Date(string="Current Date", default=fields.Datetime.now)
    official_year = fields.Float(
        string="Official Time in Years", compute="_compute_working_time", store=False
    )
    official_month = fields.Float(
        string="Official Time in Months", compute="_compute_working_time", store=False
    )
    total_working_days = fields.Integer(
        "Number of Working Days to Date", compute="_compute_working_time", store=False
    )
    work_status = fields.Selection(
        [
            ("working", "ON (đang làm việc)"),
            ("quited", "OFF (đã nghỉ việc)"),
            ("maternity_leave", "Tạm dừng (TS)"),
            ("sick_leave", "Tạm dừng (ốm đau)"),
            ("not_pay_leave", "Tạm dừng (KL)"),
        ],
        string="Tình trạng nhân viên",
        tracking=True,
    )
    maternity_leave_start = fields.Date(string="Maternity Leave Start Date")
    maternity_leave_end = fields.Date(string="Maternity Leave End Date")
    area_selection = fields.Selection(
        [("1", "North"), ("2", "South"), ("3", "Central")],
        default="1",
        string="Branch",
        required=True,
    )
    quit_time = fields.Date(string="Resignation Date")
    pay_insurance = fields.Selection(
        [("1", "Not Paid"), ("2", "Paid")], string="Insurance Payment", default="1"
    )
    insurance_start = fields.Date(string="Insurance Start Date")
    insurance_participation_period = fields.Char(
        string="Insurance Participation Period",
        compute="_compute_insurance_period",
        store=True,
    )
    official_employee_card = fields.Selection(
        [("yes", "Yes"), ("no", "No")], string="Official Employee Card"
    )
    bonus_manager_id = fields.Many2one(
        "res.users",
        string="Khen thưởng, kỷ luật",
        compute="_compute_leave_manager",
        store=True,
        readonly=False,
        domain="[('share', '=', False), ('company_ids', 'in', company_id)]",
    )
    other_approval_manager_id = fields.Many2one(
        "res.users",
        string="Duyệt khác",
        compute="_compute_leave_manager",
        store=True,
        readonly=False,
        domain="[('share', '=', False), ('company_ids', 'in', company_id)]",
    )
    bank_id = fields.Many2one("res.bank", string="Bank Name")

    bank_account_name = fields.Char(string="Số tài khoản", tracking=True)
    bank_code = fields.Char(
        string="Mã ngân hàng", related="bank_id.code", store=True, readonly=True
    )
    identification_id = fields.Char(
        groups="base.group_user",
    )
    has_timesheet = fields.Boolean(
        compute="_compute_has_timesheet",
        groups="base.group_user",
    )

    has_work_entries = fields.Boolean(
        compute="_compute_has_work_entries",
        groups="base.group_user",
    )

    account_holder = fields.Char(
        string="Chủ tài khoản",
        compute="_compute_account_holder",
        store=True,
        readonly=False,
    )
    day_off = fields.Date(
        "Ngày nghỉ việc chính thức",
    )
    gender = fields.Selection(
        [("male", "Male"), ("female", "Female"), ("other", "Other")],
        string="Giới tính",
        tracking=True,
    )
    fcm_token = fields.Char(string="Firebase Device Token")

    @api.depends(
        "attendance_ids",
        "attendance_ids.overtime_status",
        "attendance_ids.validated_overtime_hours",
    )
    def _compute_total_overtime(self):
        mapped_validated_overtimes = dict(
            self.env["hr.attendance"]._read_group(
                domain=[
                    ("overtime_status", "=", "approved"),
                    ("employee_id", "in", self.ids),
                ],
                groupby=["employee_id"],
                aggregates=["validated_overtime_hours:sum"],
            )
        )

        mapped_overtime_adjustments = dict(
            self.env["hr.attendance.overtime.line"]._read_group(
                domain=[("employee_id", "in", self.ids)],
                groupby=["employee_id"],
                aggregates=["manual_duration:sum"],
            )
        )
        mapped_ot_explanations = dict(
            self.env["hr.attendance.explanation"]._read_group(
                domain=[("state", "=", "approved"), ("employee_id", "in", self.ids)],
                groupby=["employee_id"],
                aggregates=["timeoff_hours:sum"],
            )
        )

        for employee in self:
            actual_ot = mapped_validated_overtimes.get(employee, 0)
            adj_ot = mapped_overtime_adjustments.get(employee, 0)
            expl_ot = mapped_ot_explanations.get(employee, 0)
            employee.total_overtime = actual_ot + adj_ot + expl_ot

    @api.depends("name")
    def _compute_account_holder(self):
        for rec in self:
            if rec.name:
                rec.account_holder = self._normalize_upper_no_accent(rec.name)
            else:
                rec.account_holder = False

    def recompute_account_holder(self):
        employees = self.env["hr.employee"].search([])
        for rec in employees:
            if rec.name:
                rec.account_holder = self._normalize_upper_no_accent(rec.name)
            else:
                rec.account_holder = False

    @api.model
    def _normalize_upper_no_accent(self, text):
        text_nfkd = unicodedata.normalize("NFKD", text)
        text_no_accent = "".join(c for c in text_nfkd if not unicodedata.combining(c))
        text_no_accent = text_no_accent.replace("Đ", "D").replace("đ", "d")
        return text_no_accent.upper().strip()

    @api.constrains("bank_account_name", "bank_id")
    def _check_unique_bank_account(self):
        seen = set()
        keys_to_check = []
        for rec in self:
            if not rec.bank_account_name or not rec.bank_id:
                continue
            key = (rec.bank_account_name.strip(), rec.bank_id.id)
            if key in seen:
                raise ValidationError(
                    f"Số tài khoản '{rec.bank_account_name}' đã bị trùng trong danh sách đang tạo hoặc sửa."
                )
            seen.add(key)
            keys_to_check.append(key)

        if not keys_to_check:
            return
        self.env.cr.execute(
            """
                SELECT bank_account_name, bank_id
                FROM hr_employee
                WHERE (bank_account_name, bank_id) IN %s
                  AND id NOT IN %s
            """,
            [tuple(keys_to_check), tuple(self.ids or [0])],
        )
        duplicates = self.env.cr.fetchall()
        if duplicates:
            messages = []
            for account_name, bank_id in duplicates:
                bank = self.env["res.bank"].browse(bank_id).name or f"ID {bank_id}"
                messages.append(f"- Tài khoản: '{account_name}' tại ngân hàng '{bank}'")
            raise ValidationError(
                "Các số tài khoản bị trùng:\n{}".format("\n".join(messages))
            )

    date_provide = fields.Date(string="Issued Date")
    area_provide = fields.Char(string="Issued Place")

    ward_place_of_birth = fields.Many2one(
        "res.country.ward",
        string="Xã/Phường",
        domain="[('state_id', '=?', city_place_of_birth)]",
        tracking=True,
    )
    district_place_of_birth = fields.Many2one(
        "res.country.district",
        string="Quận/Huyện",
        domain="[('state_id', '=?', city_place_of_birth)]",
        tracking=True,
    )
    city_place_of_birth = fields.Many2one(
        "res.country.state",
        string="Tỉnh/Thành phố",
        domain="[('country_id', '=?', country_of_birth)]",
        tracking=True,
    )
    permanent_house_number = fields.Char("Số nhà", tracking=True)
    current_house_number = fields.Char("Số nhà hiện tại", tracking=True)
    address_now = fields.Char(
        string="Địa chỉ hiện tại",
        tracking=True,
        compute="compute_address_now",
        store=True,
        readonly=True,
    )
    place_of_birth = fields.Char(
        "Địa chỉ thường trú",
        compute="compute_place_of_birth",
        store=True,
        readonly=True,
    )
    ward_now = fields.Many2one(
        "res.country.ward",
        string="Xã/Phường hiện tại",
        domain="[('state_id', '=?', city_now)]",
        tracking=True,
    )
    district_now = fields.Many2one(
        "res.country.district",
        string="Quận/huyện hiện tại",
        domain="[('state_id', '=?', city_now)]",
        tracking=True,
    )
    city_now = fields.Many2one(
        "res.country.state",
        string="Tỉnh/thành phố hiện tại",
        domain="[('country_id', '=?', country_of_birth)]",
        tracking=True,
    )
    ethnicity_id = fields.Many2one("ethnicity.category", string="Dân tộc")
    religion = fields.Selection(
        [
            ("yes", "Có"),
            ("no", "Không"),
        ],
        default="no",
        string="Tôn giáo",
    )
    certificate_name = fields.Char(string="Chứng chỉ")
    degree_classification = fields.Selection(
        [
            ("excellent", "Xuất sắc"),
            ("very_good", "Giỏi"),
            ("good", "Khá"),
            ("average", "Trung bình"),
            ("other", "Khác"),
        ],
        string="Xếp loại tốt nghiệp",
    )

    certificate_employee = fields.Selection(
        [
            ("master", "Thạc sỹ"),
            ("college", "Cao đẳng"),
            ("university", "Đại học"),
            ("high", "Phổ thông"),
            ("junior", "THCS"),
            ("intermediate", "Trung cấp"),
            ("other", "Khác"),
        ],
        "Trình độ học vấn",
        default="university",
        tracking=True,
    )

    tax_employee = fields.Char(string="Employee Tax")
    birthday_month = fields.Char(
        string="Birthday Month", compute="_compute_birthday_month", store=True
    )
    hr_asset_ids = fields.One2many("hr.asset", "employee_id", string="Assets and Tools")
    assets_count = fields.Integer(compute="_compute_assets_count")
    address_private = fields.Char(string="Private Address", tracking=True)

    job_position_id = fields.Many2one(
        "hr.job.position", string="Chức danh", ondelete="restrict"
    )
    job_title_id = fields.Many2one(
        "hr.job.title", string="Chức vụ", ondelete="restrict"
    )
    level_id = fields.Many2one(related="job_title_id.level_id")
    level_code_number = fields.Integer(
        string="Level Code Number", compute="_compute_level_code_number", store=True
    )
    household_id = fields.Many2one("household.category", "Hộ kinh doanh")
    position_ids = fields.Many2many(
        "hr.job", "emp_hr_job_rel", "employee_id", "job_id", "Chức danh kiêm nhiệm"
    )

    allowance_line_ids = fields.Many2many(
        "hr.allowance.line", string="Allowances line", compute="_compute_allowance"
    )
    division_id = fields.Many2one(related="department_id.division_id", store=True)
    emergency_address = fields.Char("Địa chỉ", tracking=True)
    emergency_relation = fields.Char("Mối quan hệ", tracking=True)
    spouse_phone = fields.Char("Số điện thoại")
    work_date_ids = fields.One2many(
        "employee.work.date", "employee_id", "Ngày đi làm lại của NV"
    )

    branch_id = fields.Many2one(related="department_id.branch_id")
    # Profile
    curriculum_vitae = fields.Many2many(
        "ir.attachment",
        "curriculum_vitae_file_rel",
        "employee_id",
        "attachment_id",
        string="Sơ yếu lý lịch",
    )
    has_curriculum_vitae = fields.Boolean(
        "Có sơ yếu lý lịch", compute="compute_has_curriculum_vitae", store=True
    )
    birth_certificate = fields.Many2many(
        "ir.attachment",
        "birth_certificate_rel",
        "employee_id",
        "attachment_id",
        string="Giấy khai sinh",
    )
    health_check = fields.Many2many(
        "ir.attachment",
        "health_check_rel",
        "employee_id",
        "attachment_id",
        string="Giấy khám sức khoẻ",
    )
    diploma = fields.Many2many(
        "ir.attachment",
        "diploma_rel",
        "employee_id",
        "attachment_id",
        string="Bằng cấp",
    )
    household_registration = fields.Many2many(
        "ir.attachment",
        "household_registration_rel",
        "employee_id",
        "attachment_id",
        string="Sổ hộ khẩu",
    )
    portrait = fields.Many2many(
        "ir.attachment",
        "portrait_rel",
        "employee_id",
        "attachment_id",
        string="Chân dung",
    )
    cv_file = fields.Many2many(
        "ir.attachment",
        "cv_attachment_rel",
        "employee_id",
        "attachment_id",
        string="CV",
    )
    citizen_id_card = fields.Many2many(
        "ir.attachment",
        "citizen_id_card_rel",
        "employee_id",
        "attachment_id",
        string="CCCD",
    )
    residence_certificate = fields.Many2many(
        "ir.attachment",
        "residence_certificate_rel",
        "employee_id",
        "attachment_id",
        string="Giấy xác nhận cư trú",
    )
    confidentiality_commitment = fields.Many2many(
        "ir.attachment",
        "confidentiality_commitment_rel",
        "employee_id",
        "attachment_id",
        string="Cam kết bảo mật thông tin",
    )
    staff_confirmation_letter = fields.Many2many(
        "ir.attachment",
        "residence_certificate_rel",
        "employee_id",
        "attachment_id",
        string="Giấy xác nhận nhân sự",
    )
    personnel_guarantee_letter = fields.Many2many(
        "ir.attachment",
        "residence_certificate_rel",
        "employee_id",
        "attachment_id",
        string="Giấy bảo lãnh trách nhiệm dân sự",
    )
    employee_other_document = fields.Many2many(
        "ir.attachment",
        "employee_other_document_rel",
        "employee_id",
        "attachment_id",
        string="Giấy tờ khác",
    )
    job_offer_letter = fields.Many2many(
        "ir.attachment",
        "job_offer_letter_rel",
        "employee_id",
        "attachment_id",
        string="Thư mời nhận việc",
    )
    contract_document = fields.Many2many(
        "ir.attachment",
        "contract_document_rel",
        "employee_id",
        "attachment_id",
        string="Hợp đồng",
    )
    decision_document = fields.Many2many(
        "ir.attachment",
        "decision_document_rel",
        "employee_id",
        "attachment_id",
        string="Quyết định",
    )
    presentation_document = fields.Many2many(
        "ir.attachment",
        "presentation_document_rel",
        "employee_id",
        "attachment_id",
        string="Tờ trình",
    )
    resignation_letter = fields.Many2many(
        "ir.attachment",
        "resignation_letter_rel",
        "employee_id",
        "attachment_id",
        string="Hồ sơ nghỉ việc",
    )
    other_document = fields.Many2many(
        "ir.attachment",
        "other_document_rel",
        "employee_id",
        "attachment_id",
        string="Hồ sơ khác",
    )

    profile_note = fields.Text(string="Ghi chú")
    area_category_id = fields.Many2one("area.category", string="Khu vực")
    work_location_text = fields.Char(string="Địa chỉ làm việc")
    company_name_text = fields.Char(string="Công ty")
    work_assignment = fields.Char("Phân công công việc")
    work_assignment_date = fields.Date("Ngày hiệu lực")

    @api.depends("level_id.code")
    def _compute_level_code_number(self):
        for rec in self:
            if rec.level_id and rec.level_id.code:
                try:
                    rec.level_code_number = int(rec.level_id.code[1:])
                except (ValueError, IndexError):
                    rec.level_code_number = 0
            else:
                rec.level_code_number = 0

    @api.onchange("household_id")
    def onchange_household_id(self):
        if self.household_id:
            self.work_location_text = self.household_id.address

    @api.onchange("area_category_id")
    def onchange_area_category_id(self):
        if self.area_category_id:
            self.work_location_text = self.area_category_id.address

    @api.onchange("group_id")
    def _onchange_group_id(self):
        if self.group_id:
            self.work_location_text = self.group_id.address
            self.department_id = self.group_id.department_id

    @api.onchange("department_id")
    def _onchange_department_id(self):
        if self.group_id and self.group_id.department_id != self.department_id:
            self.group_id = False

    @api.depends("department_id")
    def _compute_available_group_ids(self):
        for rec in self:
            if rec.department_id:
                rec.available_group_ids = self.env["sv.employee.group"].search(
                    [("department_id", "=", rec.department_id.id)]
                )
            else:
                rec.available_group_ids = self.env["sv.employee.group"].search([])

    @api.depends("name", "employee_code")
    def _compute_display_name(self):
        for rec in self:
            if rec.employee_code:
                rec.display_name = f"[{rec.employee_code}] {rec.name}"
            else:
                rec.display_name = rec.name

    @api.depends("permanent_house_number", "ward_place_of_birth", "city_place_of_birth")
    def compute_place_of_birth(self):
        for rec in self:
            number = (
                f"{rec.permanent_house_number}, " if rec.permanent_house_number else ""
            )
            ward = (
                f"{rec.ward_place_of_birth.name}, " if rec.ward_place_of_birth else ""
            )

            city = f"{rec.city_place_of_birth.name}" if rec.city_place_of_birth else ""
            rec.place_of_birth = number + ward + city

    @api.onchange("city_now")
    def onchange_city_now(self):
        if self.city_now:
            self.ward_now = False

    @api.onchange("city_place_of_birth")
    def onchange_city_place_of_birth(self):
        if self.city_place_of_birth:
            self.ward_place_of_birth = False

    @api.depends("current_house_number", "ward_now", "city_now")
    def compute_address_now(self):
        for rec in self:
            number = f"{rec.current_house_number}, " if rec.current_house_number else ""
            ward = f"{rec.ward_now.name}, " if rec.ward_now else ""

            city = f"{rec.city_now.name}" if rec.city_now else ""
            rec.address_now = number + ward + city

    @api.onchange("mobile_phone")
    def onchange_mobile_phone(self):
        if self.mobile_phone:
            self.private_phone = self.mobile_phone

    @api.depends("curriculum_vitae")
    def compute_has_curriculum_vitae(self):
        for rec in self:
            if rec.curriculum_vitae:
                rec.has_curriculum_vitae = True
            else:
                rec.has_curriculum_vitae = False

    @api.depends("insurance_start")
    def _compute_insurance_period(self):
        for employee in self:
            if employee.insurance_start:
                today = datetime.date.today()
                delta = relativedelta(today, employee.insurance_start)
                employee.insurance_participation_period = _("{} year {} month").format(
                    delta.years, delta.months
                )
            else:
                employee.insurance_participation_period = 0

    @api.depends("onboard_time")
    def _compute_working_time(self):
        today = datetime.date.today()
        for rec in self:
            if rec.onboard_time:
                diff = today - rec.onboard_time
                total_days = max(0, diff.days)
                rec.total_working_days = total_days
                seniority_year = round(total_days / 365.25, 2)
                rec.official_year = seniority_year
                rec.official_month = round(seniority_year * 12, 2)
            else:
                rec.total_working_days = 0
                rec.official_month = 0.0
                rec.official_year = 0.0

    @api.model
    def _cron_update_working_time(self):
        today = datetime.date.today()
        employees = self.search([("onboard_time", "!=", False)])
        for rec in employees:
            rec.total_working_days = (today - rec.onboard_time).days

    _sql_constraints = [
        (
            "uniq_code_employee",
            "unique(employee_code)",
            "Employee code must be unique!",
        ),
    ]

    @api.depends("hr_asset_ids")
    def _compute_assets_count(self):
        for employee in self:
            employee.assets_count = len(employee.hr_asset_ids)

    def action_open_assets(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Assets and Tools"),
            "res_model": "hr.asset",
            "views": [[False, "list"]],
            "context": {
                "create": 0,
            },
            "domain": [
                ("employee_id", "=", self.id),
            ],
        }

    @api.depends("birthday")
    def _compute_birthday_month(self):
        for employee in self:
            if employee.birthday:
                month = employee.birthday.strftime("%m")
                employee.birthday_month = f"Tháng {int(month)}"
            else:
                employee.birthday_month = False

    # Fixme:This code run only once, after upcode 27_3 --> Delete this code
    def _update_for_employee_code_only_one(self):
        employees = self.search([])
        for employee in employees:
            employee.employee_code = (
                self.env["ir.sequence"].next_by_code("sv.employee.code.sequence") or ""
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("employee_code"):
                seq = self.env["ir.sequence"].next_by_code("sv.employee.code.sequence")
                if seq:
                    vals["employee_code"] = seq
                else:
                    raise UserError(
                        _("Không thể tạo mã nhân viên. Vui lòng kiểm tra sequence.")
                    )
        employees = super().create(vals_list)
        history_vals_list = []
        working_process_vals_list = []
        for employee in employees:
            if employee.onboard_time and not employee.work_status_history_ids:
                history_vals_list.append(
                    {
                        "employee_id": employee.id,
                        "new_work_status": "working",
                        "start_date": employee.onboard_time,
                    }
                )
            if employee.onboard_time and not employee.working_process_ids:
                working_process_vals_list.append(
                    {
                        "employee_id": employee.id,
                        "effective_date": employee.onboard_time,
                        "area_category_id": employee.area_category_id.id,
                        "division_id": employee.division_id.id,
                        "department_id": employee.department_id.id,
                        "group_id": employee.group_id.id,
                        "level_id": employee.level_id.id,
                        "job_id": employee.job_id.id,
                    }
                )
        # Tạo hàng loạt (Bulk create) để tối ưu tốc độ nếu import nhiều nhân viên cùng lúc
        if history_vals_list:
            self.env["work.status.history"].create(history_vals_list)
        if working_process_vals_list:
            self.env["working.process"].create(working_process_vals_list)
        # for emp in employees:
        #     emp.action_send_welcome_email()
        return employees

    def action_send_welcome_email(self):
        self.ensure_one()

        mail_server = self.env["ir.mail_server"].sudo().search([], limit=1)
        employee_email = self.work_email
        manager_email = self.parent_id.work_email if self.parent_id else None

        email_from = mail_server.smtp_user
        email_to = ", ".join(list(filter(None, [employee_email, manager_email])))

        if not email_to:
            pass

        template = self.env.ref(
            "sv_hr.welcome_employee_email_template", raise_if_not_found=False
        )
        if not template:
            raise ValidationError(
                "Không tìm thấy email template: welcome_employee_email_template."
            )

        template.send_mail(
            self.id,
            force_send=True,
            email_values={
                "email_from": email_from,
                "email_to": email_to,
            },
        )

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Gửi email thành công",
                "message": f"Đã gửi thư chào mừng đến {self.name or 'nhân viên'}",
                "type": "success",
                "sticky": False,
            },
        }

    def check_and_send_birthday_emails(self):
        today = fields.Date.today()
        query = """
            SELECT id FROM hr_employee
            WHERE birthday IS NOT NULL
            AND EXTRACT(MONTH FROM birthday) = %s
            AND EXTRACT(DAY FROM birthday) = %s
            AND active = TRUE
        """
        self.env.cr.execute(query, (today.month, today.day))
        ids = [row[0] for row in self.env.cr.fetchall()]

        if ids:
            self.action_send_birthday_email(ids)

    def action_send_birthday_email(self, employee_ids):
        mail_server = self.env["ir.mail_server"].sudo().search([], limit=1)
        email_from = mail_server.smtp_user if mail_server else False

        if not email_from:
            raise ValidationError("Không tìm thấy email_from từ mail server.")

        template = self.env.ref(
            "sv_hr.birthday_email_template", raise_if_not_found=False
        )
        if not template:
            raise ValidationError(
                "Không tìm thấy email template: birthday_email_template."
            )

        for emp in self.env["hr.employee"].browse(employee_ids):
            if not emp.work_email:
                continue

            template.send_mail(
                emp.id,
                force_send=True,
                email_values={
                    "email_from": email_from,
                    "email_to": emp.work_email,
                },
            )

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Gửi email sinh nhật",
                "message": "Đã gửi thư chúc mừng sinh nhật cho nhân viên sinh nhật hôm nay.",
                "type": "success",
                "sticky": False,
            },
        }

    @api.model
    def name_search(self, name="", domain=None, operator="ilike", limit=100):
        # Odoo 19: đổi args thành domain
        domain = domain or []
        search_domain = []

        if name:
            search_domain = [
                "|",
                ("employee_code", operator, name),
                ("name", operator, name),
            ]

        if self.env.context.get("import_file") and operator == "=":
            search_domain = [
                "|",
                ("old_employee_code", "like", f"%{name}"),
                ("employee_code", operator, name),
            ]

        # Sử dụng Domain.AND theo tài liệu v19 bạn gửi
        final_domain = Domain.AND([domain, search_domain])
        records = self.search(final_domain, limit=limit)

        # Trả về kết quả (v19 khuyến khích dùng list comprehension)
        return [(record.id, record.display_name) for record in records]

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, **kwargs):
        # THÊM **kwargs vào tham số hàm để nhận 'active_test' và các tham số ẩn khác
        new_domain = []
        for cond in domain:
            if (
                isinstance(cond, (list, tuple))
                and len(cond) >= 3
                and isinstance(cond[0], str)
            ):
                field, operator, value = cond[0], cond[1], cond[2]

                # Logic search mở rộng của bạn
                if (
                    field.endswith("registration_number")
                    or field == "display_name"
                    and isinstance(value, str)
                ):
                    new_domain.extend(
                        [
                            "|",
                            (field, operator, value),
                            ("employee_code", operator, value),
                        ]
                    )
                else:
                    new_domain.append(cond)
            else:
                new_domain.append(cond)

        # Truyền **kwargs vào super()
        return super()._search(
            new_domain, offset=offset, limit=limit, order=order, **kwargs
        )

    @api.depends("department_id", "job_position_id")
    def _compute_allowance(self):
        for rec in self:
            rec.allowance_line_ids = rec.env["hr.allowance.line"].search(
                [
                    ("department_id", "=", rec.department_id.id),
                    ("job_position_id", "=", rec.job_position_id.id),
                ]
            )

    @api.model
    def get_list_employee_infor(self, **kwargs):
        domain = [("work_status", "!=", "quited")]
        is_working = kwargs.get("is_working", False)
        if is_working:
            domain = [("work_status", "!=", "quited")]
        employees = self.search(domain)
        data = []
        for emp in employees:
            data.append(
                {
                    "id": emp.id,
                    "name": emp.name,
                    "display_name": emp.display_name,
                    "employee_code": emp.employee_code,
                }
            )
        return data

    @api.model
    def change_avatar(self, employee_id, file_data_list):
        file_data = file_data_list[0] or []
        if not employee_id or not file_data:
            raise UserError("Thiếu dữ liệu nhân viên hoặc file.")

        employee = self.sudo().browse(employee_id)
        if not employee.exists():
            raise UserError(f"Không tìm thấy nhân viên với ID: {employee_id}.")

        base64_data = file_data.get("datas")
        if not base64_data:
            raise UserError("Thiếu dữ liệu ảnh (base64).")

        try:
            employee.write({"image_1920": base64_data})
            return True
        except Exception as exc:
            raise UserError("Không thể upload avatar, vui lòng thử lại.") from exc

    @api.model
    def get_employee_infor(self):
        employee = self.sudo().search([("user_id", "=", self._uid)], limit=1)
        data = {}
        list_parent = []
        if employee.parent_id:
            list_parent = [
                {"name": employee.parent_id.name, "id": employee.parent_id.id}
            ]
        list_child = []
        if employee:
            childs = self.sudo().search([("parent_id", "=", employee.id)])
            for c in childs:
                list_child.append({"name": c.name, "id": c.id})

            children_ids = []
            for child in employee.children_ids:
                field_info = child.fields_get(["gender"])["gender"]
                selection_dict = dict(field_info["selection"])
                label_gender = selection_dict.get(child.gender, "")
                children_ids.append(
                    {
                        "name": child.name if child.name else "",
                        "birthday": child.date if child.date else "",
                        "gender": label_gender,
                    }
                )

            field_info = employee.fields_get(["certificate_employee"])[
                "certificate_employee"
            ]
            selection_dict = dict(field_info["selection"])
            label_certificate = selection_dict.get(employee.certificate_employee, "")
            image_url = f"/employee/avatar/{employee.id}"

            security_groups = [
                "sv_security.sv_branch_manager",
                "sv_security.sv_manager",
                "sv_security.sv_division_manager",
                "sv_security.sv_c_and_b",
                "sv_security.sv_c_and_b_manager",
                "sv_security.sv_hr_manager",
                "sv_security.sv_director",
                "base.group_system",
            ]
            access_staff_transfer = False
            for group_xml_id in security_groups:
                try:
                    if self.env.user.has_group(group_xml_id):
                        access_staff_transfer = True
                        break
                except Exception:
                    continue

            data = {
                "name": employee.name if employee.name else "",
                "employee_id": employee.id if employee.id else 0,
                "employee_code": employee.employee_code
                if employee.employee_code
                else "",
                "old_employee_code": employee.old_employee_code
                if employee.old_employee_code
                else "",
                "job_id": employee.job_id.id if employee.job_id else 0,
                "job_name": employee.job_id.name if employee.job_id else "",
                "group_id": employee.group_id.id if employee.group_id else 0,
                "group_name": employee.group_id.name if employee.group_id else "",
                "department_id": employee.department_id.id
                if employee.department_id
                else 0,
                "department_name": employee.department_id.name
                if employee.department_id
                else "",
                "area_category_id": employee.area_category_id.id
                if employee.area_category_id
                else 0,
                "area_category_name": employee.area_category_id.name
                if employee.area_category_id
                else "",
                "work_location_text": employee.work_location_text
                if employee.work_location_text
                else "",
                "mobile_phone": employee.mobile_phone if employee.mobile_phone else "",
                "work_email": employee.work_email if employee.work_email else "",
                "onboard_time": employee.onboard_time if employee.onboard_time else "",
                "offical_contract_date": employee.official_contract_date
                if employee.official_contract_date
                else "",
                "parent": list_parent,
                "child": list_child,
                "birthday": employee.birthday if employee.birthday else "",
                "identification_id": employee.identification_id
                if employee.identification_id
                else "",
                "area_provide": employee.area_provide if employee.area_provide else "",
                "date_provide": employee.date_provide if employee.date_provide else "",
                "private_email": employee.private_email
                if employee.private_email
                else "",
                "place_of_birth": employee.place_of_birth
                if employee.place_of_birth
                else "",
                "address_now": employee.address_now if employee.address_now else "",
                "bank_account_name": employee.bank_account_name
                if employee.bank_account_name
                else "",
                "account_holder": employee.account_holder
                if employee.account_holder
                else "",
                "bank_id": employee.bank_id.id if employee.bank_id else 0,
                "bank_name": employee.bank_id.name if employee.bank_id else "",
                "emergency_contact": employee.emergency_contact
                if employee.emergency_contact
                else "",
                "emergency_relation": employee.emergency_relation
                if employee.emergency_relation
                else "",
                "emergency_phone": employee.emergency_phone
                if employee.emergency_phone
                else "",
                "marital": "",
                "marital_label": "",
                "count_children": employee.count_children
                if employee.count_children
                else 0,
                "children_ids": children_ids,
                "certificate_employee": label_certificate if label_certificate else "",
                "study_school": employee.study_school if employee.study_school else "",
                "study_field": employee.study_field if employee.study_field else "",
                "image_url": image_url,
                "register_account": True,
                "access_staff_transfer": access_staff_transfer,
            }
        return data

    @api.model
    def get_employee_profile_attachments(self):
        """
        API: Lấy danh sách đính kèm hồ sơ nhân viên.
        """
        employee = self.sudo().search([("user_id", "=", self._uid)], limit=1)
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên.")

        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        fields_map = {
            "cv_file": "CV",
            "citizen_id_card": "CCCD",
            "curriculum_vitae": "Sơ yếu lý lịch",
            "birth_certificate": "Giấy khai sinh",
            "health_check": "Giấy khám sức khỏe",
            "residence_certificate": "Giấy xác nhận cư trú",
            "diploma": "Bằng cấp",
            "staff_confirmation_letter": "Giấy xác nhận nhân sự",
            "personnel_guarantee_letter": "Giấy bảo lãnh trách nhiệm dân sự",
            "employee_other_document": "Giấy tờ khác",
        }
        result = {}
        for field_name, label in fields_map.items():
            attachments = getattr(employee, field_name)
            file_list = []

            for att in attachments:
                att.write({"public": True})
                file_list.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "download_url": f"{base_url}/web/content/{att.id}",
                        "url": f"{base_url}/recheck/image/{att.id}",
                    }
                )
            result[field_name] = {"label": label, "files": file_list}

        return {
            "employee_id": employee.id,
            "employee_name": employee.name,
            "attachments": result,
        }

    @api.model
    def get_company_profile_attachments(self):
        """
        API: Lấy danh sách đính kèm hồ sơ nhân viên liên quan đến Công ty (Hợp đồng, Quyết định, v.v.).
        """
        employee = self.sudo().search([("user_id", "=", self._uid)], limit=1)
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên liên kết với tài khoản này.")
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        fields_map = {
            "job_offer_letter": "Thư mời nhận việc",
            "contract_document": "Hợp đồng",
            "decision_document": "Quyết định",
            "presentation_document": "Tờ trình",
            "resignation_letter": "Hồ sơ nghỉ việc",
            "other_document": "Hồ sơ khác",
            "confidentiality_commitment": "Cam kết bảo mật thông tin",
        }
        result = {}
        for field_name, label in fields_map.items():
            attachments = getattr(employee, field_name)
            file_list = []
            for att in attachments:
                att.write({"public": True})
                file_list.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "url": f"{base_url}/recheck/image/{att.id}",
                        "download_url": f"{base_url}/web/content/{att.id}",
                    }
                )
            result[field_name] = {"label": label, "files": file_list}
        return {
            "employee_id": employee.id,
            "employee_name": employee.name,
            "attachments": result,
        }

    @api.model
    def get_org_chart(self, employee_id=None):
        """
        Trả thông tin sơ đồ tổ chức:
        - Cấp trên (đệ quy lên)
        - Cấp dưới trực tiếp
        - Có thống kê số lượng cấp dưới trực tiếp & gián tiếp
        """
        employee = (
            self.sudo().browse(employee_id)
            if employee_id
            else self.sudo().search([("user_id", "=", self._uid)], limit=1)
        )
        if not employee:
            return {}

        def count_subordinates(emp):
            """
            Đếm số lượng cấp dưới trực tiếp & gián tiếp
            """
            direct_subs = self.sudo().search_count([("parent_id", "=", emp.id)])
            total_subs = direct_subs
            # Đệ quy tìm cấp dưới của cấp dưới
            children = self.sudo().search([("parent_id", "=", emp.id)])
            for c in children:
                total_subs += count_subordinates(c)[1]  # cộng số gián tiếp
            return direct_subs, total_subs

        def get_employee_data(emp):
            """Trả thông tin cơ bản của 1 nhân viên"""
            direct_subs, total_subs = count_subordinates(emp)
            image_url = f"/employee/avatar/{emp.id}" if emp else ""
            return {
                "id": emp.id,
                "name": emp.name,
                "job_name": emp.job_id.name if emp.job_id else "",
                "employee_code": emp.employee_code or "",
                # 'image': emp.image_1920.decode('utf-8') if emp.image_1920 else None,
                "direct_subordinates": direct_subs,
                "total_subordinates": total_subs,
                "image_url": image_url,
            }

        # --- Đệ quy tìm cấp trên ---
        parents = []
        current_parent = employee.parent_id
        while current_parent:
            parents.append(get_employee_data(current_parent))
            current_parent = current_parent.parent_id
        parents = parents[::-1]  # đảo thứ tự: cấp cao nhất lên đầu

        # --- Cấp dưới trực tiếp ---
        children = [
            get_employee_data(child)
            for child in self.sudo().search([("parent_id", "=", employee.id)])
        ]

        # --- Nhân viên hiện tại ---
        data = get_employee_data(employee)
        data.update(
            {
                "parents": parents,
                "children": children,
            }
        )
        return data

    @api.model
    def get_approval_infor(self):
        current_user_id = self._uid
        approval_data = {
            "approve_hr_attendance_explanation": False,
            "approve_hr_leave": False,
            "approve_resignation_letter": False,
            "approve_staff_transfer": False,
        }
        model_mapping = {
            "hr.attendance.explanation": "approve_hr_attendance_explanation",
            "hr.leave": "approve_hr_leave",
            "resignation.letter": "approve_resignation_letter",
            "staff.transfer": "approve_staff_transfer",
        }
        templates = (
            self.env["approval.template"]
            .sudo()
            .search([("model_name", "in", list(model_mapping.keys()))])
        )
        for template in templates:
            target_key = model_mapping.get(template.model_name)
            if approval_data[target_key]:
                continue
            has_permission = any(
                current_user_id in stage.users.ids
                for stage in template.stages
                if stage.stage_id
            )
            if has_permission:
                approval_data[target_key] = True
        return approval_data

    def recompute_employee_infor(self):
        employees = self.search([])
        employees._compute_account_holder()

    @api.model
    def upload_cv_file(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh CV cho employee.
        :param file_data_list: danh sách file [{'name':..., 'datas':..., 'mimetype':...}]
        :return: list attachment IDs
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        # employee = self.sudo().browse(employee_id)
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []
        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(f"Lỗi khi tạo attachment cho CV {filename}: {e}")

        if new_attachment_ids:
            employee.write({"cv_file": [(4, att_id) for att_id in new_attachment_ids]})

        return new_attachment_ids

    @api.model
    def delete_cv_file_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh CV đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.cv_file.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách CV của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"cv_file": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh CCCD ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_citizen_id(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh CCCD cho employee.

        :param file_data_list: danh sách file [{'name':..., 'datas':..., 'mimetype':...}]
        :return: list attachment IDs
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        # employee = self.sudo().browse(employee_id)
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(f"Lỗi khi tạo attachment cho CCCD {filename}: {e}")

        if new_attachment_ids:
            employee.write(
                {"citizen_id_card": [(4, att_id) for att_id in new_attachment_ids]}
            )

        return new_attachment_ids

    @api.model
    def delete_citizen_id_card_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh CCCD đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.citizen_id_card.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách CCCD của nhân viên. Không thể xóa.",
            }

        try:
            employee.write({"citizen_id_card": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh CCCD ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_curriculum_vitae(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh sơ yếu lý lịch cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        # employee = self.sudo().browse(employee_id)
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho sơ yếu lý lịch {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {"curriculum_vitae": [(4, att_id) for att_id in new_attachment_ids]}
            )

        return new_attachment_ids

    @api.model
    def delete_curriculum_vitae_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh sơ yếu lý lịch đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.curriculum_vitae.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách sơ yếu lý lịch của nhân viên. Không thể xóa.",
            }

        try:
            employee.write({"curriculum_vitae": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh sơ yếu lý lịch ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_birth_certificate(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Giấy khai sinh cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho Giấy khai sinh {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {"birth_certificate": [(4, att_id) for att_id in new_attachment_ids]}
            )

        return new_attachment_ids

    @api.model
    def delete_birth_certificate_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Giấy khai sinh đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.birth_certificate.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Giấy khai sinh của nhân viên. Không thể xóa.",
            }

        try:
            employee.write({"birth_certificate": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Giấy khai sinh ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_health_check(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Giấy khám sức khỏe cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho Giấy khám sức khỏe {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {"health_check": [(4, att_id) for att_id in new_attachment_ids]}
            )

        return new_attachment_ids

    @api.model
    def delete_health_check_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Giấy khám sức khỏe đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.health_check.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Giấy khám sức khỏe của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"health_check": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Giấy khám sức khỏe ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_residence_certificate(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Giấy xác nhận cư trú cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho Giấy xác nhận cư trú {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {
                    "residence_certificate": [
                        (4, att_id) for att_id in new_attachment_ids
                    ]
                }
            )

        return new_attachment_ids

    @api.model
    def delete_residence_certificate_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Giấy xác nhận cư trú đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.residence_certificate.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Giấy xác nhận cư trú của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"residence_certificate": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Giấy xác nhận cư trú ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_diploma(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Bằng cấp trú cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(f"Lỗi khi tạo attachment cho Bằng cấp {filename}: {e}")

        if new_attachment_ids:
            employee.write({"diploma": [(4, att_id) for att_id in new_attachment_ids]})

        return new_attachment_ids

    @api.model
    def delete_diploma_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Bằng cấp đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.diploma.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Bằng cấp của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"diploma": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Bằng cấp ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_staff_confirmation_letter(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Giấy xác nhận nhân sự trú cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho Giấy xác nhận nhân sự {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {
                    "staff_confirmation_letter": [
                        (4, att_id) for att_id in new_attachment_ids
                    ]
                }
            )

        return new_attachment_ids

    @api.model
    def delete_staff_confirmation_letter_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Giấy xác nhận nhân sự đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.staff_confirmation_letter.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Giấy xác nhận nhân sự của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"staff_confirmation_letter": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Giấy xác nhận nhân sự ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_personnel_guarantee_letter(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Giấy bảo lãnh trách nhiệm dân sự cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho Giấy bảo lãnh trách nhiệm dân sự {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {
                    "personnel_guarantee_letter": [
                        (4, att_id) for att_id in new_attachment_ids
                    ]
                }
            )

        return new_attachment_ids

    @api.model
    def delete_personnel_guarantee_letter_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Giấy bảo lãnh trách nhiệm dân sự đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.personnel_guarantee_letter.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Giấy bảo lãnh trách nhiệm dân sự của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"personnel_guarantee_letter": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Giấy bảo lãnh trách nhiệm dân sự ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.model
    def upload_employee_other_document(self, _, file_data_list):
        """
        API Mobile: Upload danh sách ảnh Giấy tờ khác cho employee.
        """
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên")
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "hr.employee",
                        "res_id": employee.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi tạo attachment cho Giấy tờ khác {filename}: {e}"
                )

        if new_attachment_ids:
            employee.write(
                {
                    "employee_other_document": [
                        (4, att_id) for att_id in new_attachment_ids
                    ]
                }
            )

        return new_attachment_ids

    @api.model
    def delete_employee_other_document_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh Giấy tờ khác đã upload cho nhân viên.
        """
        attachment_id = kwargs.get("attachment_id")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id"}
        if not employee.exists():
            return {"success": False, "message": "Không tìm thấy nhân viên"}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in employee.employee_other_document.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách Giấy tờ khác của nhân viên. Không thể xóa.",
            }
        try:
            employee.write({"employee_other_document": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa ảnh Giấy tờ khác ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}
