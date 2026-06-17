import pytz
from odoo import api, models, fields, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_round
from datetime import datetime, date
from functools import partial

HOURS_PER_DAY = 8.0


class HrLeave(models.Model):
    _inherit = "hr.leave"

    refuse_reason = fields.Text(string="Lí do từ chối")
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên"
    )
    division_id = fields.Many2one(
        "sv.division", related="employee_id.division_id", string="Khối"
    )
    group_id = fields.Many2one(
        "sv.employee.group", string="Nhóm/ Chi nhánh", related="employee_id.group_id"
    )
    type = fields.Selection(
        [
            ("leave", "Đơn xin nghỉ (Phép, Bù, KL, CĐ)"),
            ("overtime", "Tăng ca"),
            ("work", "Phiếu công tác"),
        ],
        string="Phân loại",
        default="leave",
    )
    overtime_type = fields.Selection(
        [
            ("opening", "Khai trương"),
            ("promotion", "Triển khai CTKM"),
            ("inventory", "Kiểm kê"),
            ("overtime", "Tăng ca làm việc"),
        ],
        string="Loại tăng ca",
    )
    allocation = fields.Selection(
        [("leave", "Quỹ nghỉ bù"), ("salary", "Tính vào lương"), ("other", "Khác")],
        string="Phân bổ",
        compute="compute_allocation",
        store=True,
    )

    leave_hours = fields.Float(
        "Giờ công quy đổi", help="Chỉ dùng cho loại quỹ nghỉ bù, nghỉ k lương"
    )
    real_number_work = fields.Float(
        "Số ngày công quy đổi",
        help="Chỉ dùng cho loại quỹ nghỉ bù, nghỉ k lương",
        compute="compute_real_number_work",
        store=True,
        digits=(16, 2),
    )
    number_work = fields.Float(
        "Số ngày công quy đổi",
        help="Chỉ dùng cho loại quỹ nghỉ bù, nghỉ k lương",
        compute="compute_number_work",
        store=True,
        digits=(16, 2),
    )
    is_nb_leave = fields.Boolean("Nghỉ theo giờ", compute="compute_is_nb_leave")
    coefficient = fields.Float("Hệ số", compute="compute_coefficient", store=True)
    app_coefficient = fields.Float(
        "Hệ số tăng ca",
    )
    allocation_hours_remaining = fields.Float("Số giờ nghỉ bù còn lại")
    number_work_hours = fields.Float(
        "Số giờ nghỉ bù quy đổi", compute="_compute_number_work_hours", store=True
    )
    allocation_remaining = fields.Float(
        string="Số ngày phép còn lại", related="employee_id.allocation_remaining"
    )
    resource_calendar_id = fields.Many2one(tracking=True)
    actual_resource_calendar_id = fields.Many2one(
        "resource.calendar",
        string="Ca làm việc thực tế",
        compute="compute_actual_resource_calendar_id",
        store=True,
    )
    day_type = fields.Selection(
        [
            ("normal", "Ngày thường"),
            ("week_off", "Ngày nghỉ tuần"),
            ("holiday", "Ngày nghỉ lễ"),
        ],
        string="Loại ngày",
        compute="compute_day_type",
        store=True,
    )
    code = fields.Char(
        "Mã phiếu",
        copy=False,
        readonly=True,
        default=lambda self: self.env["ir.sequence"].next_by_code("hr.leave.seq"),
    )
    number_minutes = fields.Float(
        "Số phút tăng ca tối thiểu", compute="compute_coefficient", store=True
    )
    remaining_days_by_type = fields.Float(
        string="Số ngày/ giờ phép còn lại",
        compute="_compute_remaining_days_by_type",
        store=False,
    )
    remaining_days_display = fields.Char(
        string="Số ngày/giờ phép còn lại",
        compute="_compute_remaining_days_display",
        store=False,
    )
    hours_of_break = fields.Float(
        "Số giờ nghỉ giữa ca",
    )
    hours_overtime = fields.Float(
        "Số giờ tăng ca", compute="compute_hours_overtime", store=True
    )
    # hours_leave_allocation = fields.Float('Số giờ phân bổ vào quỹ nghỉ bù')
    # hours_salary_allocation = fields.Float('Số giờ phân bổ vào lương')
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    job_title_id = fields.Many2one(
        "hr.job.title", string="Chức vụ", related="employee_id.job_title_id", store=True
    )
    level_id = fields.Many2one(
        related="job_title_id.level_id",
    )
    att_file = fields.Many2many(
        "ir.attachment",
        "att_overtime_file_rel",
        "overtime_file_id",
        "attachment_id",
        "Đính kèm file",
    )
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "hr_leave_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_leave_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    @api.depends("real_number_work")
    def compute_number_work(self):
        for rec in self:
            rec.number_work = rec.real_number_work

    @api.depends(
        "employee_id", "employee_id.area_category_id", "overtime_type", "day_type"
    )
    def compute_allocation(self):
        for rec in self:
            rec.allocation = False
            if rec.employee_id and rec.employee_id.area_category_id:
                for coeff in rec.employee_id.area_category_id.coefficient_ids:
                    if (
                        coeff.overtime_type == rec.overtime_type
                        and coeff.day_type == rec.day_type
                    ):
                        rec.allocation = coeff.payment_method
                        break

    @api.depends("employee_id", "day_type", "overtime_type")
    def compute_number_minutes(self):
        Overtime = self.env["overtime.coefficient"]
        for rec in self:
            # rec.coefficient = 1.0
            rec.number_minutes = 0
            area = rec.employee_id.area_category_id
            overtime_type = rec.overtime_type
            if not (area and overtime_type and rec.day_type):
                continue
            coeff = Overtime.search(
                [
                    ("area_id", "=", area.id),
                    ("overtime_type", "=", overtime_type),
                    ("day_type", "=", rec.day_type),
                ],
                limit=1,
            )
            if coeff:
                # rec.coefficient = coeff.coefficient
                rec.number_minutes = coeff.number_minutes

    @api.onchange("number_of_hours")
    def _onchange_number_of_hours(self):
        for rec in self:
            if rec.number_of_hours:
                rec.leave_hours = rec.number_of_hours

    @api.depends("hours_of_break", "request_hour_to", "request_hour_from")
    def compute_hours_overtime(self):
        for rec in self:
            rec.hours_overtime = 0.0
            if rec.type == "overtime":
                raw_hours = abs(rec.request_hour_to - rec.request_hour_from)
                rec.hours_overtime = max(raw_hours - rec.hours_of_break, 0)

    @api.depends(
        "holiday_status_id",
        "number_of_days",
        "leave_hours",
        "employee_id",
        "holiday_status_id.request_unit",
    )
    def compute_real_number_work(self):
        for rec in self:
            rec.real_number_work = 0.0
            if not rec.holiday_status_id:
                continue
            if rec.holiday_status_id.request_unit == "hour":
                calendar = rec.employee_id.resource_calendar_id
                if calendar:
                    # lấy số giờ làm việc thực tế của ngày nghỉ
                    work_hours = calendar.max_daily_work_hours
                else:
                    work_hours = 8.0
                if work_hours > 0:
                    rec.real_number_work = round(rec.leave_hours / work_hours, 3)

            else:
                rec.real_number_work = rec.number_of_days

    @api.depends("holiday_status_id")
    def compute_is_nb_leave(self):
        for rec in self:
            rec.is_nb_leave = False
            if rec.holiday_status_id and rec.holiday_status_id.request_unit == "hour":
                rec.is_nb_leave = True

    @api.onchange("request_hour_from", "leave_hours")
    def _onchange_nb_leave_hours(self):
        for rec in self:
            if rec.is_nb_leave and rec.request_hour_from and rec.leave_hours:
                rec.request_hour_to = rec.request_hour_from + rec.leave_hours

    def _compute_remaining_days_by_type(self):
        current_date = date.today()
        for leave in self:
            leave.remaining_days_by_type = 0
            if not leave.holiday_status_id or not leave.employee_id:
                continue

            allocations = self.env["hr.leave.allocation"].search(
                [
                    ("employee_id", "=", leave.employee_id.id),
                    ("holiday_status_id", "=", leave.holiday_status_id.id),
                    ("date_from", "<=", current_date),
                    "|",
                    ("date_to", "=", False),
                    ("date_to", ">=", current_date),
                ]
            )

            if not allocations:
                continue

            leaves_taken = leave.employee_id._get_consumed_leaves(
                leave.holiday_status_id
            )[0]

            remaining_value = 0
            for allocation in leaves_taken[leave.employee_id].get(
                leave.holiday_status_id, {}
            ):
                if (
                    allocation
                    and allocation.date_from <= current_date
                    and (not allocation.date_to or allocation.date_to >= current_date)
                ):
                    virtual_remaining_leaves = leaves_taken[leave.employee_id][
                        leave.holiday_status_id
                    ][allocation]["virtual_remaining_leaves"]

                    # 🟢 Phân biệt theo đơn vị request_unit
                    if leave.holiday_status_id.request_unit == "hour":
                        # giữ nguyên giờ
                        remaining_value += virtual_remaining_leaves
                    elif leave.holiday_status_id.request_unit in ["day", "half_day"]:
                        remaining_value += virtual_remaining_leaves
                    else:
                        # fallback giống mặc định
                        remaining_value += virtual_remaining_leaves / (
                            leave.employee_id.resource_calendar_id.hours_per_day
                            or HOURS_PER_DAY
                        )

            leave.remaining_days_by_type = float_round(
                remaining_value, precision_digits=2
            )

    def _compute_remaining_days_display(self):
        for leave in self:
            if leave.holiday_status_id.request_unit == "hour":
                leave.remaining_days_display = f"{leave.remaining_days_by_type:g} giờ"
            else:
                leave.remaining_days_display = f"{leave.remaining_days_by_type:g} ngày"

    @api.model_create_multi
    def create(self, vals_list):
        sequence_code = "hr.leave.seq"
        current_year = datetime.now().year
        for vals in vals_list:
            if not vals.get("type"):
                vals["type"] = "leave"
            if vals.get("code", _("New")) == _("New"):
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["code"] = next_seq or f"S/{current_year}/00000"
        return super().create(vals_list)

    @api.depends_context("uid")
    def _compute_description(self):
        super()._compute_description()
        for leave in self:
            if leave.type == "overtime" and leave.employee_id and not leave.name:
                leave.name = f"Phiếu tăng ca - {leave.employee_id.name}"
            if leave.type == "work" and leave.employee_id:
                leave.name = f"Phiếu công tác - {leave.employee_id.name}"

    @api.depends("employee_id", "day_type", "overtime_type", "app_coefficient")
    def compute_coefficient(self):
        Overtime = self.env["overtime.coefficient"]
        for rec in self:
            rec.coefficient = 1.0
            rec.number_minutes = 0
            area = rec.employee_id.area_category_id
            overtime_type = rec.overtime_type
            if not area:
                continue
            coeff = Overtime.search(
                [
                    ("area_id", "=", area.id),
                    ("overtime_type", "=", overtime_type),
                    ("day_type", "=", rec.day_type),
                ],
                limit=1,
            )
            if coeff:
                rec.coefficient = coeff.coefficient
                rec.number_minutes = coeff.number_minutes
            if rec.app_coefficient:
                rec.coefficient = rec.app_coefficient

    @api.depends("request_date_from", "resource_calendar_id")
    def compute_day_type(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        CalendarLeave = self.env["resource.calendar.leaves"]
        for rec in self:
            rec.day_type = False
            if not rec.request_date_from:
                continue

            explain_date = rec.request_date_from
            holidays = CalendarLeave.search([("resource_id", "=", False)])
            holiday_found = any(
                leave.date_from.astimezone(tz).date()
                <= explain_date
                <= leave.date_to.astimezone(tz).date()
                for leave in holidays
            )
            if holiday_found:
                rec.day_type = "holiday"
                continue
            calendar = rec.resource_calendar_id
            if not calendar:
                continue

            weekday = rec.request_date_from.weekday()
            filter_func = partial(lambda a, wd: int(a.dayofweek) == wd, wd=weekday)
            attendance = calendar.attendance_ids.filtered(filter_func)

            if not attendance:
                rec.day_type = "week_off"
            else:
                rec.day_type = "normal"

    @api.depends("employee_id")
    def _compute_resource_calendar_id(self):
        # res = super()._compute_resource_calendar_id()
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.resource_calendar_id = False
            employee = rec.employee_id
            day = rec.request_date_from.day
            month = str(rec.request_date_from.month)
            year = rec.request_date_from.year
            employees = self.mapped("employee_id")
            group_map = {emp.id: emp.group_id.id for emp in employees if emp.group_id}
            sheets = self.env["shift.assignment.sheet"].search(
                [
                    ("month", "=", month),
                    ("year", "=", year),
                    ("group_id", "in", list(group_map.values())),
                ]
            )
            sheet_map = {s.group_id.id: s for s in sheets}
            shift_lines = sheets.mapped("line_ids")
            line_map = {
                line.employee_id.id: line for line in shift_lines if line.employee_id
            }

            if not employee:
                continue
            calendar = None
            # is_off = False
            group_id = employee.group_id.id
            sheet = sheet_map.get(group_id)
            if sheet:
                shift_line = line_map.get(employee.id)
                if shift_line:
                    field_name = f"day_{day}"
                    if hasattr(shift_line, field_name):
                        calendar = getattr(shift_line, field_name)
                        # loại bỏ ca 'Off'
                        if calendar and calendar.name.strip().lower() == "off":
                            calendar = None
                            # is_off = True

            # group = employee.group_id
            att_date_local = (
                datetime.combine(rec.request_date_from, datetime.min.time())
                .replace(tzinfo=tz)
                .date()
            )
            # required_shift = bool(group and group.required_shift)
            # is_business = bool(group and group.is_business)
            if not calendar:
                # if is_off or (not calendar and not required_shift and not is_business):
                contract = self.env["hr.version"].search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("contract_date_start", "<=", att_date_local),
                        "|",
                        ("contract_date_end", ">=", att_date_local),
                        ("contract_date_end", "=", False),
                    ],
                    limit=1,
                    order="contract_date_start desc",
                )
                if contract:
                    calendar = contract.resource_calendar_id

            if calendar and calendar.calendar_id:
                rec.resource_calendar_id = calendar.calendar_id
            elif calendar:
                rec.resource_calendar_id = calendar
        # return res

    @api.depends("employee_id", "request_date_from")
    def compute_actual_resource_calendar_id(self):
        """không cần ca này nữa"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.actual_resource_calendar_id = False
            employee = rec.employee_id
            day = rec.request_date_from.day
            month = str(rec.request_date_from.month)
            year = rec.request_date_from.year
            employees = self.mapped("employee_id")
            group_map = {emp.id: emp.group_id.id for emp in employees if emp.group_id}
            sheets = self.env["shift.assignment.sheet"].search(
                [
                    ("month", "=", month),
                    ("year", "=", year),
                    ("group_id", "in", list(group_map.values())),
                ]
            )
            sheet_map = {s.group_id.id: s for s in sheets}
            shift_lines = sheets.mapped("line_ids")
            line_map = {
                line.employee_id.id: line for line in shift_lines if line.employee_id
            }

            if not employee:
                continue
            calendar = None

            group_id = employee.group_id.id
            sheet = sheet_map.get(group_id)
            if sheet:
                shift_line = line_map.get(employee.id)
                if shift_line:
                    field_name = f"day_{day}"
                    if hasattr(shift_line, field_name):
                        calendar = getattr(shift_line, field_name)

            group = employee.group_id
            att_date_local = (
                datetime.combine(rec.request_date_from, datetime.min.time())
                .replace(tzinfo=tz)
                .date()
            )
            required_shift = bool(group and group.required_shift)
            is_business = bool(group and group.is_business)
            if not calendar and not required_shift and not is_business:
                contract = self.env["hr.version"].search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("contract_date_start", "<=", att_date_local),
                        "|",
                        ("contract_date_end", ">=", att_date_local),
                        ("contract_date_end", "=", False),
                    ],
                    limit=1,
                    order="contract_date_start desc",
                )
                if contract:
                    calendar = contract.resource_calendar_id

            if calendar and calendar.calendar_id:
                rec.actual_resource_calendar_id = calendar.calendar_id
            elif calendar:
                rec.actual_resource_calendar_id = calendar

    @api.constrains("type", "request_date_from", "request_date_to")
    def check_overtime_request_date(self):
        for rec in self:
            if rec.type == "overtime" and rec.request_date_from != rec.request_date_to:
                raise ValidationError("Phiếu tăng ca chỉ được tạo trong ngày.")

    @api.depends("number_of_hours", "coefficient")
    def _compute_number_work_hours(self):
        for rec in self:
            rec.number_work_hours = rec.number_of_hours * rec.coefficient
            # if rec.duration_display:
            #     match = re.match(r"(\d+):(\d+)", rec.duration_display)
            #     if match:
            #         hours = int(match.group(1))
            #         minutes = int(match.group(2))
            #         total_hours = hours + minutes / 60
            #         rec.number_work_hours = total_hours * rec.coefficient

    @api.constrains("employee_id", "day_type")
    def check_constrains_day_type(self):
        for rec in self:
            if (
                rec.day_type == "normal"
                and rec.type == "overtime"
                and rec.employee_id
                and rec.employee_id.level_id
                and rec.employee_id.level_id.code in ("L1", "L2", "L3", "L4")
            ):
                raise ValidationError(
                    "Nhân viên này không có quyền tạo phiếu Tăng ca theo ngày thường."
                )

    @api.constrains("request_date_from", "employee_id", "holiday_status_id")
    def _check_birthday_leave_month(self):
        for holiday in self:
            if (
                holiday.holiday_status_id
                and holiday.holiday_status_id.x_leave_type_code == "SN"
            ):
                if not holiday.employee_id.birthday:
                    raise ValidationError(
                        _(
                            "Nhân viên [%s] chưa có thông tin Ngày sinh. Vui lòng cập nhật hồ sơ để sử dụng chế độ nghỉ sinh nhật!"
                        )
                        % holiday.employee_id.name
                    )
                birthday_month = holiday.employee_id.birthday.month
                leave_month = holiday.request_date_from.month
                if birthday_month != leave_month:
                    raise ValidationError(
                        _(
                            "Loại nghỉ 'Sinh nhật' chỉ được áp dụng trong tháng sinh của bạn (Tháng %s). Ngày bạn chọn đang thuộc Tháng %s."
                        )
                        % (birthday_month, leave_month)
                    )

    @api.onchange("type")
    def onchange_type(self):
        if self.type:
            self.holiday_status_id = False
        if self.type == "overtime":
            self.holiday_status_id = self.env["hr.leave.type"].search(
                [("x_leave_type_code", "=", "OT")], limit=1
            )

    def action_refuse(self):
        current_employee = self.env.user.employee_id
        if any(
            holiday.state not in ["confirm", "validate", "validate1"]
            for holiday in self
        ):
            raise UserError(
                _(
                    "Time off request must be confirmed or validated in order to refuse it."
                )
            )

        self._notify_manager()
        validated_holidays = self.filtered(lambda hol: hol.state == "validate1")
        validated_holidays.write(
            {"state": "refuse", "first_approver_id": current_employee.id}
        )
        (self - validated_holidays).write(
            {"state": "refuse", "second_approver_id": current_employee.id}
        )
        # Delete the meeting
        self.mapped("meeting_id").write({"active": False})
        # Post a second message, more verbose than the tracking message
        for holiday in self:
            if holiday.employee_id.user_id:
                user_tz = pytz.timezone(holiday.tz)
                utc_tz = pytz.utc.localize(holiday.date_from).astimezone(user_tz)
                holiday.message_post(
                    body=_(
                        "Your %(leave_type)s planned on %(date)s has been refused",
                        leave_type=holiday.holiday_status_id.display_name,
                        date=utc_tz.replace(tzinfo=None),
                    ),
                    partner_ids=holiday.employee_id.user_id.partner_id.ids,
                )

        self.activity_update()
        return True

    @api.depends("number_of_hours", "number_of_days", "leave_type_request_unit")
    def _compute_duration_display(self):
        for leave in self:
            duration = leave.number_of_days
            unit = _("days")
            display = f"{float_round(duration, precision_digits=2):g} {unit}"
            if leave.leave_type_request_unit == "hour":
                hours, minutes = divmod(abs(leave.number_of_hours) * 60, 60)
                if leave.holiday_status_id.x_leave_type_code == "OT":
                    hours, minutes = divmod(
                        abs(leave.request_hour_from - leave.request_hour_to) * 60, 60
                    )
                minutes = round(minutes)
                if minutes == 60:
                    minutes = 0
                    hours += 1
                duration = "%d:%02d" % (hours, minutes)
                unit = _("hours")
                display = f"{duration} {unit}"
            leave.duration_display = display

    def set_to_cancel(self):
        self.write({"state": "cancel"})

    def action_recompute_fields(self):
        self._compute_duration()
        self._compute_duration_display()
        self.compute_day_type()
        self.compute_coefficient()
        self._compute_number_work_hours()
        self.compute_real_number_work()
        self._compute_resource_calendar_id()
