# pylint: disable=too-many-nested-blocks
from odoo import models, fields, api, _
from datetime import datetime, time, timedelta, date
import pytz
from functools import partial
from odoo.exceptions import ValidationError, UserError
from dateutil.relativedelta import relativedelta
from collections import defaultdict
import logging

_logger = logging.getLogger(__name__)


class AttendanceExplanation(models.Model):
    _name = "hr.attendance.explanation"
    _description = "Attendance Explanation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "explanation_date desc"

    name = fields.Char(
        string="Mã phiếu",
        copy=False,
        readonly=True,
        default=lambda self: self.env["ir.sequence"].next_by_code(
            "hr.attendance.explanation"
        ),
    )

    employee_id = fields.Many2one("hr.employee", string="Employee", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    company_id = fields.Many2one(
        "res.company", related="employee_id.company_id", string="Company"
    )
    department_id = fields.Many2one(
        "hr.department", related="employee_id.department_id", string="Department"
    )
    group_id = fields.Many2one(
        "sv.employee.group", related="employee_id.group_id", string="Group", store=True
    )
    division_id = fields.Many2one(
        "sv.division", related="department_id.division_id", string="Division"
    )
    job_id = fields.Many2one("hr.job", related="employee_id.job_id", string="Job Title")
    job_id_calendar_ids = fields.Many2many(
        "resource.calendar",
        compute="_compute_job_calendar_ids",
        help="Trường ẩn hỗ trợ lọc domain trên giao diện",
    )

    @api.depends("job_id")
    def _compute_job_calendar_ids(self):
        for rec in self:
            if rec.job_id and rec.job_id.resource_calendar_ids:
                rec.job_id_calendar_ids = rec.job_id.resource_calendar_ids.ids
            else:
                rec.job_id_calendar_ids = False

    exp_name = fields.Char(string="Lý do giải trình")
    explanation_date = fields.Date(string="Ngày giải trình", required=True, copy=False)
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
    explanation_reason = fields.Selection(
        [
            ("check_in_missing", "Quên chấm đến"),
            ("check_out_missing", "Quên chấm về"),
            ("late", "Đi muộn"),
            ("early_leave", "Về sớm"),
            ("movement", "Ghi nhận công di chuyển"),
            ("collaborate", "Công tác"),
            ("inventory", "Kiểm kê"),
            ("opening", "Khai trương"),
            ("promotion", "Triển khai CTKM"),
            ("overtime", "Tăng ca làm việc"),
            ("other", "Khác"),
        ],
        string="Loại giải trình",
        required=True,
    )
    address_explanation_ids = fields.Many2many(
        "sv.employee.group",
        "attendance_explanation_group_rel",
        "address_explanation_id",
        "group_id",
        "Địa điểm công tác",
    )
    work_address = fields.Char("Địa điểm công tác")
    actual_resource_calendar_id = fields.Many2one(
        "resource.calendar",
        string="Ca làm việc thực tế",
        compute="compute_actual_resource_calendar_id",
        store=True,
    )
    attendance_id = fields.Many2one(
        "hr.attendance",
        string="Bản ghi chấm công",
        compute="compute_attendance_id",
        store=True,
    )
    actual_check_in = fields.Datetime(
        string="Check in (thực tế)", compute="compute_check_in_out", store=True
    )
    actual_check_out = fields.Datetime(
        string="Check out (thực tế)", compute="compute_check_in_out", store=True
    )
    explained_resource_calendar_id = fields.Many2one(
        "resource.calendar", string="Ca làm việc (Giải trình)", required=True
    )
    explained_check_in = fields.Datetime(string="Check in (Giải trình)", copy=False)
    explained_check_out = fields.Datetime(string="Check out (Giải trình)", copy=False)
    arrive_start_time = fields.Datetime("Thời gian di chuyển đến (Từ)", copy=False)
    arrive_end_time = fields.Datetime("Thời gian di chuyển đến (Đến)", copy=False)
    overtime_first_start = fields.Datetime("Tăng ca lần 1 (Từ)", copy=False)
    overtime_first_end = fields.Datetime("Tăng ca lần 1 (Đến)", copy=False)
    overtime_second_start = fields.Datetime("Tăng ca lần 2 (Từ)", copy=False)
    overtime_second_end = fields.Datetime("Tăng ca lần 2 (Đến)", copy=False)
    leave_start_time = fields.Datetime("Thời gian di chuyển về (Từ)", copy=False)
    leave_end_time = fields.Datetime("Thời gian di chuyển về (Đến)", copy=False)
    move_time = fields.Float(
        "Tổng thời gian di chuyển",
        help="Tổng thời gian di chuyển (giờ)",
        compute="compute_move_time",
        store=True,
    )
    coefficient = fields.Float(
        "Hệ số",
        compute="compute_coefficient",
        store=True,
        readonly=False,
        inverse="_inverse_coefficient",
    )
    number_minutes = fields.Float(
        "Số phút tăng ca tối thiểu",
        compute="compute_coefficient",
        store=True,
        inverse="_inverse_coefficient",
    )
    actual_work = fields.Float(
        "Công thực tế", compute="compute_actual_work", store=True
    )
    explanation_work = fields.Float(
        "Công giải trình",
        compute="compute_explanation_work",
        store=True,
        digits=(16, 2),
        tracking=True,
    )
    overtime_hours = fields.Float(
        "Giờ tăng ca", compute="_compute_overtime_hours", store=True
    )
    overtime_hours_convert = fields.Float(
        "Giờ tăng ca quy đổi", compute="compute_overtime_hours_convert", store=True
    )
    timeoff_hours = fields.Float(
        "Tổng giờ tăng ca thực tế",
        compute="compute_timeoff_hours",
        store=True,
        help="Số giờ nghỉ bù = Giờ tăng ca + Thời gian di chuyển ngoài ca",
    )
    allocated_buffer_hours = fields.Float(
        string="Số giờ phân bổ nghỉ bù",
        compute="compute_salary_hours",
        store=True,
        copy=False,
        tracking=True,
    )
    days_nb_allocated = fields.Float(
        string="Số ngày đã phân bổ nghỉ bù",
        default=0.0,
        copy=False,
    )
    salary_hours = fields.Float(
        string="Số giờ tăng ca phân bổ lương",
        compute="compute_salary_hours",
        store=True,
    )
    work_time_from = fields.Float(
        "Làm việc từ", compute="compute_work_time_range", store=True
    )
    work_time_to = fields.Float(
        "Làm việc đến", compute="compute_work_time_range", store=True
    )
    late_minutes = fields.Float(
        "Số phút đi muộn", compute="compute_late_early_minutes", store=True
    )
    early_leave_minutes = fields.Float(
        "Số phút về sớm", compute="compute_late_early_minutes", store=True
    )
    evidence_attachment = fields.Many2many(
        "ir.attachment",
        "evidence_attachment_rel",
        "evidence_attachment_id",
        "attachment_id",
        "Bằng chứng giải trình",
    )

    move_time_in_work = fields.Float(
        "Thời gian di chuyển trong ca", compute="compute_move_time", store=True
    )
    move_time_out_work = fields.Float(
        "Thời gian di chuyển ngoài ca", compute="compute_move_time", store=True
    )
    move_time_in_salary = fields.Float(
        "Số giờ di chuyển phân bổ lương", compute="compute_salary_hours", store=True
    )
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
        tracking=True,
    )
    allocation = fields.Selection(
        [
            ("leave", "Quỹ nghỉ bù"),
            ("salary", "Tính vào lương"),
            ("other", "Khác"),
            ("attendance", "Tính vào công"),
        ],
        string="Phân bổ",
        compute="compute_allocation",
        store=True,
    )
    x_approval_progress_ids = fields.One2many(
        "approval.progress",
        "attendance_explanation_id",
        "Tiến trình phê duyệt",
        copy=False,
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "attendance_explanation_approver_rel",
        "explanation_id",
        "user_id",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    is_trial_day = fields.Boolean(
        "Ngày làm thử việc", compute="_compute_is_trial_day", store=True, readonly=False
    )
    allocation_id = fields.Many2one(
        "hr.leave.allocation", "Phân bổ nghỉ bù", copy=False
    )
    is_holiday = fields.Float(
        "Công Nghỉ lễ",
        compute="compute_is_holiday",
        store=True,
    )
    hours_of_break = fields.Float(
        "Số giờ nghỉ giữa ca",
    )

    attendance_date = fields.Date(
        string="Ngày chấm công",
        compute="_compute_attendance_date",
    )
    standard_work = fields.Float(
        string="Công chuẩn",
        compute="_compute_standard_work",
    )
    dayofweek = fields.Selection(
        [
            ("0", "Thứ Hai"),
            ("1", "Thứ Ba"),
            ("2", "Thứ Tư"),
            ("3", "Thứ Năm"),
            ("4", "Thứ Sáu"),
            ("5", "Thứ bảy"),
            ("6", "Chủ nhật"),
        ],
        "Ngày trong tuần",
        compute="compute_actual_day_type",
    )
    actual_day_type = fields.Selection(
        [
            ("normal", "Ngày thường"),
            ("week_off", "Ngày nghỉ tuần"),
            ("holiday", "Ngày nghỉ lễ"),
        ],
        string="Loại ngày",
        compute="compute_actual_day_type",
    )
    violation_attendance = fields.Selection(
        [
            ("no", "Không vi phạm"),
            ("forget", "Quên chấm công"),
            ("late", "Đi muộn về sớm"),
        ],
        string="Vi phạm chấm công",
        default="no",
    )
    is_missing_check = fields.Boolean(string="Quên chấm công", default=False)
    late_or_early = fields.Boolean(string="Đi muộn về sớm", default=False)
    late = fields.Boolean(string="Đi muộn", default=False)
    early = fields.Boolean(string="Về sớm", default=False)
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    _sql_constraints = [
        (
            "unique_employee_date_explanation",
            "unique(employee_id, explanation_date)",
            "Nhân viên đã có một phiếu giải trình trong ngày!",
        )
    ]

    @api.depends("actual_check_in")
    def _compute_attendance_date(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            if rec.actual_check_in:
                local_dt = rec.actual_check_in.astimezone(tz)
                rec.attendance_date = local_dt.date()
            else:
                rec.attendance_date = False

    @api.depends("attendance_date", "actual_resource_calendar_id")
    def compute_actual_day_type(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        CalendarLeave = self.env["resource.calendar.leaves"]
        for rec in self:
            rec.actual_day_type = False
            rec.dayofweek = False
            if not rec.attendance_date:
                continue

            explain_date = rec.attendance_date
            rec.dayofweek = str(explain_date.weekday())
            holidays = CalendarLeave.search([("resource_id", "=", False)])
            holiday_found = any(
                leave.date_from.astimezone(tz).date()
                <= explain_date
                <= leave.date_to.astimezone(tz).date()
                for leave in holidays
            )

            if holiday_found:
                rec.actual_day_type = "holiday"
                continue
            calendar = rec.actual_resource_calendar_id
            if not calendar:
                continue
            weekday = int(rec.dayofweek)
            filter_func = partial(lambda a, wd: int(a.dayofweek) == wd, wd=weekday)
            attendance = calendar.attendance_ids.filtered(filter_func)
            if not attendance:
                rec.actual_day_type = "week_off"
            else:
                rec.actual_day_type = "normal"

    @api.depends("actual_resource_calendar_id", "dayofweek")
    def _compute_standard_work(self):
        for rec in self:
            rec.standard_work = 0.0
            calendar = rec.actual_resource_calendar_id
            if not calendar or rec.dayofweek is None:
                continue
            weekday = int(rec.dayofweek)
            day_hours_map = {
                0: calendar.day_0_hours_work,
                1: calendar.day_1_hours_work,
                2: calendar.day_2_hours_work,
                3: calendar.day_3_hours_work,
                4: calendar.day_4_hours_work,
                5: calendar.day_5_hours_work,
                6: calendar.day_6_hours_work,
            }
            day_standard_hours = day_hours_map.get(weekday, 0.0)
            rec.standard_work = day_standard_hours

    @api.model
    def to_vn_datetime(self, dt):
        """
        Chuyển đổi đối tượng datetime từ UTC sang múi giờ Việt Nam (GMT+7)
        và trả về dưới dạng chuỗi định dạng YYYY-MM-DD HH:MM:SS.
        """
        if not dt:
            return ""
        if isinstance(dt, str):
            try:
                dt = fields.Datetime.to_datetime(dt)
            except Exception:
                return dt
        VN_TZ = pytz.timezone("Asia/Ho_Chi_Minh")
        dt_utc = (
            pytz.utc.localize(dt)
            if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None
            else dt
        )
        dt_vn = dt_utc.astimezone(VN_TZ)
        return dt_vn.strftime("%Y-%m-%d %H:%M:%S")

    @api.onchange("explanation_reason", "actual_check_in", "actual_check_out")
    def onchange_explanation_reason(self):
        # if self.explanation_reason == 'movement':
        self.explained_check_in = self.actual_check_in
        self.explained_check_out = self.actual_check_out

    @api.depends(
        "day_type",
        "overtime_hours",
        "explained_resource_calendar_id",
        "employee_id",
        "coefficient",
        "explanation_work",
    )
    def compute_is_holiday(self):
        for rec in self:
            rec.is_holiday = 0
            if rec.day_type == "holiday":
                if (
                    rec.employee_id.area_category_id
                    and rec.employee_id.area_category_id.type in ("office", "inventory")
                ):
                    rec.is_holiday = 1
                    continue

                calendar = rec.explained_resource_calendar_id
                number_work = calendar.number_work if calendar else 0
                if calendar:
                    hours = (
                        calendar.max_daily_work_hours
                        if calendar.max_daily_work_hours
                        else 8
                    )
                    if rec.explanation_work >= number_work:
                        rec.is_holiday = (
                            rec.explanation_work
                            + round(rec.overtime_hours / hours * number_work, 3)
                        ) * rec.coefficient
                    # if rec.overtime_hours / hours * number_work >= 1:
                    #     rec.is_holiday = round(rec.overtime_hours_convert / hours * number_work, 3)
                    else:
                        rec.is_holiday = (
                            1
                            + rec.explanation_work
                            + round(rec.overtime_hours / hours, 3) * rec.coefficient
                        )

    @api.depends("employee_id", "explanation_date")
    def _compute_is_trial_day(self):
        emp_ids = list(set(self.mapped("employee_id").ids))
        if not emp_ids:
            for rec in self:
                rec.is_trial_day = False
            return
        self.env.cr.execute(
            """
                SELECT v.employee_id, v.contract_date_start, v.contract_date_end,
                       ct.code_contract_type = 'trial' AS is_trial
                FROM hr_version v
                LEFT JOIN hr_contract_type ct ON ct.id = v.contract_type_id
                WHERE v.employee_id = ANY(%s)
                  AND v.contract_date_start IS NOT NULL
            """,
            [emp_ids],
        )

        contract_data = self.env.cr.fetchall()
        contract_map = defaultdict(list)
        for emp_id, contract_date_start, contract_date_end, is_trial in contract_data:
            contract_map[emp_id].append(
                {
                    "start": contract_date_start,
                    "end": contract_date_end or date.max,
                    "is_trial": is_trial,
                }
            )
        for rec in self:
            rec.is_trial_day = False
            att_date = rec.explanation_date
            if att_date and rec.employee_id:
                contracts = contract_map.get(rec.employee_id.id, [])
                for contract in contracts:
                    if contract["start"] <= att_date <= contract["end"]:
                        rec.is_trial_day = contract["is_trial"]
                        break

    @api.constrains(
        "overtime_first_start",
        "overtime_first_end",
        "overtime_second_start",
        "overtime_second_end",
        "explanation_date",
    )
    def _check_overtime_periods(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            if not rec.explanation_date:
                continue
            local_start = tz.localize(datetime.combine(rec.explanation_date, time.min))
            local_end = tz.localize(datetime.combine(rec.explanation_date, time.max))
            if rec.overtime_first_start:
                ot1_start = rec.overtime_first_start.astimezone(tz)
                if not local_start <= ot1_start <= local_end:
                    raise ValidationError(
                        f"Tăng ca lần 1 (Từ) phải nằm trong ngày {rec.explanation_date} (giờ VN)"
                    )
            if rec.overtime_first_end:
                ot1_end = rec.overtime_first_end.astimezone(tz)
                if not local_start <= ot1_end <= local_end:
                    raise ValidationError(
                        f"Tăng ca lần 1 (Đến) phải nằm trong ngày {rec.explanation_date} (giờ VN)"
                    )
            if rec.overtime_first_start and not rec.overtime_first_end:
                raise ValidationError(
                    "Bạn phải nhập 'Tăng ca lần 1 (Đến)' khi đã nhập 'Từ'."
                )
            if (
                rec.overtime_first_start
                and rec.overtime_first_end
                and rec.overtime_first_end <= rec.overtime_first_start
            ):
                raise ValidationError("'Tăng ca lần 1 (Đến)' phải lớn hơn 'Từ'.")

            if rec.overtime_second_start:
                ot2_start = rec.overtime_second_start.astimezone(tz)
                if not local_start <= ot2_start <= local_end:
                    raise ValidationError(
                        f"Tăng ca lần 2 (Từ) phải nằm trong ngày {rec.explanation_date} (giờ VN)"
                    )
            if rec.overtime_second_end:
                ot2_end = rec.overtime_second_end.astimezone(tz)
                if not local_start <= ot2_end <= local_end:
                    raise ValidationError(
                        f"Tăng ca lần 2 (Đến) phải nằm trong ngày {rec.explanation_date} (giờ VN)"
                    )
            if rec.overtime_second_start and not rec.overtime_second_end:
                raise ValidationError(
                    "Bạn phải nhập 'Tăng ca lần 2 (Đến)' khi đã nhập 'Từ'."
                )
            if (
                rec.overtime_second_start
                and rec.overtime_second_end
                and rec.overtime_second_end <= rec.overtime_second_start
            ):
                raise ValidationError("'Tăng ca lần 2 (Đến)' phải lớn hơn 'Từ'.")

    @api.depends(
        "overtime_first_start",
        "overtime_first_end",
        "overtime_second_start",
        "overtime_second_end",
        "number_minutes",
        "hours_of_break",
    )
    def _compute_overtime_hours(self):
        # if rec.explanation_reason in ('collaborate', 'opening', 'promotion', 'inventory', 'overtime'):
        for rec in self:
            total_hours = 0.0
            rec.overtime_hours = 0.0
            if rec.overtime_first_start and rec.overtime_first_end:
                total_hours += (
                    rec.overtime_first_end - rec.overtime_first_start
                ).total_seconds() / 3600.0
            if rec.overtime_second_start and rec.overtime_second_end:
                total_hours += (
                    rec.overtime_second_end - rec.overtime_second_start
                ).total_seconds() / 3600.0
            number_minutes = rec.number_minutes if rec.number_minutes else 0
            total_hours -= rec.hours_of_break
            if total_hours >= (number_minutes or 0) / 60.0:
                rec.overtime_hours = round(total_hours, 3)

    @api.constrains("explained_check_in", "explained_check_out", "explanation_date")
    def _check_datetime_matches_date(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")

        for rec in self:
            if (
                not rec.explanation_date
                or not rec.explained_check_in
                or not rec.explained_check_out
            ):
                continue
            local_start = tz.localize(datetime.combine(rec.explanation_date, time.min))
            local_end = tz.localize(datetime.combine(rec.explanation_date, time.max))
            check_in_local = None
            check_out_local = None
            if rec.explained_check_in:
                check_in_local = rec.explained_check_in.astimezone(tz)
                if not local_start <= check_in_local <= local_end:
                    raise ValidationError(
                        f"Check in phải nằm trong ngày {rec.explanation_date} (giờ VN)"
                    )
            if rec.explained_check_out:
                check_out_local = rec.explained_check_out.astimezone(tz)
                if not local_start <= check_out_local <= local_end:
                    raise ValidationError(
                        f"Check out phải nằm trong ngày {rec.explanation_date} (giờ VN)"
                    )
            if check_in_local and check_out_local and check_out_local <= check_in_local:
                raise ValidationError("Check out phải lớn hơn Check in")

    def _subtract_leave_minutes(self, actual_start, actual_end, leave_intervals):
        """Tính số phút làm việc thực tế sau khi trừ thời gian nghỉ phép chồng lấn."""
        worked_minutes = max((actual_end - actual_start).total_seconds() / 60, 0.0)
        if not worked_minutes:
            return 0.0

        for leave_start, leave_end in leave_intervals:
            if leave_end <= actual_start or leave_start >= actual_end:
                continue  # không giao nhau
            overlap_start = max(actual_start, leave_start)
            overlap_end = min(actual_end, leave_end)
            overlap_minutes = max(
                (overlap_end - overlap_start).total_seconds() / 60, 0.0
            )
            worked_minutes -= overlap_minutes
            if worked_minutes <= 0:
                return 0.0
        return worked_minutes

    @api.depends(
        "actual_check_in",
        "actual_check_out",
        "actual_day_type",
        "actual_resource_calendar_id",
        "dayofweek",
        "attendance_date",
        "standard_work",
    )
    def compute_actual_work(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.actual_work = 0.0
            child_minutes = 0.0
            if rec.employee_id and rec.attendance_date:
                valid_children = rec.employee_id.children_ids.filtered(
                    lambda c: isinstance(c.date, date)
                )

                if valid_children:
                    child = valid_children.sorted(lambda c: c.date, reverse=True)[:1]
                    child_birth_date = child.date
                    if child_birth_date:
                        end_date = child_birth_date + relativedelta(months=12)
                        if child_birth_date <= rec.attendance_date <= end_date:
                            child_minutes = 60.0

            # nếu ca là OFF thì công = 0
            if (
                rec.actual_resource_calendar_id
                and rec.actual_resource_calendar_id.name
                and rec.actual_resource_calendar_id.name.lower() == "off"
            ):
                continue

            number_work = (
                getattr(rec.actual_resource_calendar_id, "number_work", 1.0) or 1.0
            )
            calendar = rec.actual_resource_calendar_id
            total_required_minutes = max(
                calendar.day_0_minutes_work,
                calendar.day_1_minutes_work,
                calendar.day_2_minutes_work,
                calendar.day_3_minutes_work,
                calendar.day_4_minutes_work,
                calendar.day_5_minutes_work,
                calendar.day_6_minutes_work,
            )
            weekday = int(rec.dayofweek)
            day_hours_map = {
                0: calendar.day_0_hours_work,
                1: calendar.day_1_hours_work,
                2: calendar.day_2_hours_work,
                3: calendar.day_3_hours_work,
                4: calendar.day_4_hours_work,
                5: calendar.day_5_hours_work,
                6: calendar.day_6_hours_work,
            }
            day_standard_hours = day_hours_map.get(weekday, 0.0)
            full_day = 1 if day_standard_hours == number_work else 0
            # if rec.attendance_id.full_work and rec.actual_day_type == 'normal':
            #     rec.actual_work = rec.standard_work
            #     continue

            if (
                rec.employee_id
                and rec.employee_id.job_id
                and getattr(rec.employee_id.job_id, "is_regional_director", False)
            ):
                if rec.actual_check_in or rec.actual_check_out:
                    if rec.actual_day_type == "normal":
                        rec.actual_work = rec.standard_work
                    continue

            if rec.actual_check_in == rec.actual_check_out:
                continue
            if not (
                rec.actual_check_in
                and rec.actual_check_out
                and rec.actual_resource_calendar_id
                and rec.dayofweek
            ):
                continue

            attendance_lines = [
                line
                for line in calendar.attendance_ids
                if int(line.dayofweek) == weekday and line.day_period != "lunch"
            ]
            if not attendance_lines:
                continue

            check_in_local = rec.actual_check_in.astimezone(tz)
            check_out_local = rec.actual_check_out.astimezone(tz)

            flexible_hour = getattr(calendar, "flexible_attendance", 0.0) or 0.0
            break_minutes = calendar.break_minutes or 0.0
            total_worked_minutes = 0.0
            total_actual_work_ratio = 0.0
            morning_late_minutes = 0.0
            morning_late = False
            late_1hour = afternoon = False
            attendance_lines.sort(key=lambda l: l.hour_from)

            # Lấy tất cả giải trình công hợp lệ trong ngày
            leave_records = self.env["hr.leave"].search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "=", "validate"),
                    (
                        "date_from",
                        "<=",
                        datetime.combine(rec.attendance_date, time.max).astimezone(
                            pytz.utc
                        ),
                    ),
                    (
                        "date_to",
                        ">=",
                        datetime.combine(rec.attendance_date, time.min).astimezone(
                            pytz.utc
                        ),
                    ),
                ]
            )
            leave_intervals = [
                (lv.date_from.astimezone(tz), lv.date_to.astimezone(tz))
                for lv in leave_records
            ]
            leave_intervals.sort(key=lambda x: x[0])
            merged_leaves = []
            for interval in leave_intervals:
                if not merged_leaves or interval[0] > merged_leaves[-1][1]:
                    merged_leaves.append(list(interval))
                else:
                    merged_leaves[-1][1] = max(merged_leaves[-1][1], interval[1])
            leave_intervals = merged_leaves

            if break_minutes == 0:
                for idx, line in enumerate(attendance_lines):
                    hour_from = line.hour_from
                    hour_to = line.hour_to
                    ca_start = tz.localize(
                        datetime.combine(
                            rec.attendance_date,
                            time(int(hour_from), int((hour_from % 1) * 60)),
                        )
                    )
                    ca_end = tz.localize(
                        datetime.combine(
                            rec.attendance_date,
                            time(int(hour_to), int((hour_to % 1) * 60)),
                        )
                    )

                    if idx == 0:
                        flex_start = ca_start + timedelta(hours=flexible_hour)
                        flex_end = ca_end + timedelta(hours=flexible_hour)
                        if check_in_local <= ca_start:
                            actual_start = ca_start
                            actual_end = min(check_out_local, ca_end)
                        elif check_in_local <= flex_start:
                            actual_start = check_in_local
                            morning_late_minutes = (
                                check_in_local - ca_start
                            ).total_seconds() / 60.0
                            morning_late = True
                            morning_end = ca_end + timedelta(
                                minutes=morning_late_minutes
                            )
                            actual_end = min(check_out_local, morning_end)
                        else:
                            actual_start = check_in_local
                            actual_end = min(check_out_local, flex_end)
                            morning_late = True
                            late_1hour = True
                            morning_late_minutes = flexible_hour * 60.0
                            if check_in_local > ca_end:
                                actual_start = check_in_local
                                actual_end = ca_end
                                afternoon = True

                        worked_minutes = rec._subtract_leave_minutes(
                            actual_start, actual_end, leave_intervals
                        )
                        total_worked_minutes += worked_minutes
                    if idx > 0:
                        flex_start = ca_start
                        flex_end = ca_end
                        if morning_late and not late_1hour:
                            check_in_local = ca_start + timedelta(
                                minutes=morning_late_minutes
                            )
                            flex_start += timedelta(minutes=morning_late_minutes)
                            flex_end += timedelta(minutes=morning_late_minutes)
                        if morning_late and late_1hour and not afternoon:
                            flex_start = ca_start
                            flex_end = ca_end
                            check_in_local = max(check_in_local, flex_start)
                        if morning_late and late_1hour and afternoon:
                            flex_end = ca_end + timedelta(hours=flexible_hour)
                            check_in_local = max(check_in_local, flex_start)

                        if check_in_local <= ca_start:
                            actual_start = ca_start
                            actual_end = min(check_out_local, flex_end)
                            # actual_end = min(check_out_local, ca_end)
                        elif check_in_local <= flex_start:
                            actual_start = flex_start
                            actual_end = min(check_out_local, flex_end)
                        else:
                            actual_start = check_in_local
                            actual_end = min(check_out_local, flex_end)

                        worked_minutes = rec._subtract_leave_minutes(
                            actual_start, actual_end, leave_intervals
                        )
                        total_worked_minutes += worked_minutes

            # Xử lý trường hợp có nghỉ giữa ca
            if break_minutes > 0:
                line = attendance_lines[0]
                hour_from = line.hour_from
                hour_to = line.hour_to
                ca_start = tz.localize(
                    datetime.combine(
                        rec.attendance_date,
                        time(int(hour_from), int((hour_from % 1) * 60)),
                    )
                )
                ca_end = tz.localize(
                    datetime.combine(
                        rec.attendance_date, time(int(hour_to), int((hour_to % 1) * 60))
                    )
                )

                actual_start = max(check_in_local, ca_start)
                actual_end = min(check_out_local, ca_end)
                worked_minutes = rec._subtract_leave_minutes(
                    actual_start, actual_end, leave_intervals
                )
                worked_minutes = max(worked_minutes - break_minutes, 0.0)
                total_worked_minutes += worked_minutes
            if full_day:
                total_actual_work_ratio = (
                    min(
                        total_worked_minutes / (total_required_minutes - child_minutes),
                        1.0,
                    )
                    if total_required_minutes > 0
                    else 0.0
                )
            else:
                total_actual_work_ratio = (
                    min(total_worked_minutes / total_required_minutes, 0.5)
                    if total_required_minutes > 0
                    else 0.0
                )
                if child_minutes:
                    total_actual_work_ratio = (
                        min(
                            total_worked_minutes
                            / (total_required_minutes / 2 - child_minutes),
                            0.5,
                        )
                        if total_required_minutes > 0
                        else 0.0
                    )
            if afternoon and total_actual_work_ratio > 0.5:
                total_actual_work_ratio = 0.5

            if rec.actual_day_type == "normal":
                rec.actual_work = number_work * round(total_actual_work_ratio, 3)

    @api.depends(
        "explained_check_in",
        "explained_check_out",
        "explained_resource_calendar_id",
        "explanation_date",
        "move_time_in_work",
        "allocation",
    )
    def compute_explanation_work(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.explanation_work = 0.0
            total_worked_minutes = 0.0
            child_minutes = 0.0
            if not rec.explanation_date:
                continue
            if rec.employee_id and rec.explanation_date:
                valid_children = rec.employee_id.children_ids.filtered(
                    lambda c: isinstance(c.date, date)
                )

                if valid_children:
                    child = valid_children.sorted(lambda c: c.date, reverse=True)[:1]
                    child_birth_date = child.date
                    if child_birth_date:
                        end_date = child_birth_date + relativedelta(months=12)
                        if child_birth_date <= rec.explanation_date <= end_date:
                            child_minutes = 60.0

            if not (rec.explained_resource_calendar_id and rec.explanation_date):
                continue
            # nếu ca là OFF thì công = 0
            if (
                rec.explained_resource_calendar_id
                and rec.explained_resource_calendar_id.name
                and rec.explained_resource_calendar_id.name.lower() == "off"
            ):
                continue
            calendar = rec.explained_resource_calendar_id
            total_required_minutes = max(
                calendar.day_0_minutes_work,
                calendar.day_1_minutes_work,
                calendar.day_2_minutes_work,
                calendar.day_3_minutes_work,
                calendar.day_4_minutes_work,
                calendar.day_5_minutes_work,
                calendar.day_6_minutes_work,
            )
            number_work = getattr(calendar, "number_work", 1.0) or 1.0
            weekday = int(rec.explanation_date.weekday())
            day_hours_map = {
                0: calendar.day_0_hours_work,
                1: calendar.day_1_hours_work,
                2: calendar.day_2_hours_work,
                3: calendar.day_3_hours_work,
                4: calendar.day_4_hours_work,
                5: calendar.day_5_hours_work,
                6: calendar.day_6_hours_work,
            }
            day_standard_hours = day_hours_map.get(weekday, 0.0)
            full_day = 1 if day_standard_hours == number_work else 0

            attendance_lines = [
                line
                for line in calendar.attendance_ids
                if int(line.dayofweek) == weekday and line.day_period != "lunch"
            ]
            if not attendance_lines:
                continue

            flexible_hour = getattr(calendar, "flexible_attendance", 0.0) or 0.0
            break_minutes = calendar.break_minutes or 0.0
            total_actual_work_ratio = 0.0
            morning_late_minutes = 0.0
            morning_late = False
            late_1hour = afternoon = False
            attendance_lines.sort(key=lambda l: l.hour_from)

            # Lấy tất cả giải trình công hợp lệ trong ngày
            leave_records = self.env["hr.leave"].search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "=", "validate"),
                    (
                        "date_from",
                        "<=",
                        datetime.combine(rec.explanation_date, time.max).astimezone(
                            pytz.utc
                        ),
                    ),
                    (
                        "date_to",
                        ">=",
                        datetime.combine(rec.explanation_date, time.min).astimezone(
                            pytz.utc
                        ),
                    ),
                ]
            )
            leave_intervals = [
                (lv.date_from.astimezone(tz), lv.date_to.astimezone(tz))
                for lv in leave_records
            ]
            leave_intervals.sort(key=lambda x: x[0])
            merged_leaves = []
            for interval in leave_intervals:
                if not merged_leaves or interval[0] > merged_leaves[-1][1]:
                    merged_leaves.append(list(interval))
                else:
                    merged_leaves[-1][1] = max(merged_leaves[-1][1], interval[1])
            leave_intervals = merged_leaves

            if rec.explained_check_in and rec.explained_check_out:
                check_in_local = rec.explained_check_in.astimezone(tz)
                check_out_local = rec.explained_check_out.astimezone(tz)
                if break_minutes == 0:
                    for idx, line in enumerate(attendance_lines):
                        hour_from = line.hour_from
                        hour_to = line.hour_to
                        # required_minutes = (hour_to - hour_from) * 60
                        # total_required_minutes += required_minutes
                        ca_start = tz.localize(
                            datetime.combine(
                                rec.explanation_date,
                                time(int(hour_from), int((hour_from % 1) * 60)),
                            )
                        )
                        ca_end = tz.localize(
                            datetime.combine(
                                rec.explanation_date,
                                time(int(hour_to), int((hour_to % 1) * 60)),
                            )
                        )

                        if idx == 0:
                            flex_start = ca_start + timedelta(hours=flexible_hour)
                            flex_end = ca_end + timedelta(hours=flexible_hour)
                            if check_in_local <= ca_start:
                                actual_start = ca_start
                                actual_end = min(check_out_local, ca_end)
                            elif check_in_local <= flex_start:
                                actual_start = check_in_local
                                morning_late_minutes = (
                                    check_in_local - ca_start
                                ).total_seconds() / 60.0
                                morning_late = True
                                morning_end = ca_end + timedelta(
                                    minutes=morning_late_minutes
                                )
                                actual_end = min(check_out_local, morning_end)
                            else:
                                actual_start = check_in_local
                                actual_end = min(check_out_local, flex_end)
                                morning_late = True
                                late_1hour = True
                                morning_late_minutes = flexible_hour * 60.0
                                if check_in_local > ca_end:
                                    actual_start = check_in_local
                                    actual_end = ca_end
                                    afternoon = True
                            # worked_minutes = max((actual_end - actual_start).total_seconds() / 60, 0.0)
                            worked_minutes = rec._subtract_leave_minutes(
                                actual_start, actual_end, leave_intervals
                            )
                            total_worked_minutes += worked_minutes
                        if idx > 0:
                            flex_start = ca_start
                            flex_end = ca_end
                            if morning_late and not late_1hour:
                                check_in_local = ca_start + timedelta(
                                    minutes=morning_late_minutes
                                )
                                flex_start += timedelta(minutes=morning_late_minutes)
                                flex_end += timedelta(minutes=morning_late_minutes)
                            if morning_late and late_1hour and not afternoon:
                                flex_start = ca_start
                                flex_end = ca_end
                                check_in_local = max(check_in_local, flex_start)
                            if morning_late and late_1hour and afternoon:
                                flex_end = ca_end + timedelta(hours=flexible_hour)
                                check_in_local = max(check_in_local, flex_start)

                            if check_in_local <= ca_start:
                                actual_start = ca_start
                                actual_end = min(check_out_local, flex_end)
                                # actual_end = min(check_out_local, ca_end)
                            elif check_in_local <= flex_start:
                                actual_start = flex_start
                                actual_end = min(check_out_local, flex_end)
                            else:
                                actual_start = check_in_local
                                actual_end = min(check_out_local, flex_end)
                            # worked_minutes = max((actual_end - actual_start).total_seconds() / 60, 0.0)
                            worked_minutes = rec._subtract_leave_minutes(
                                actual_start, actual_end, leave_intervals
                            )
                            total_worked_minutes += worked_minutes

                # Xử lý trường hợp có nghỉ giữa ca
                if break_minutes > 0:
                    line = attendance_lines[0]
                    hour_from = line.hour_from
                    hour_to = line.hour_to
                    ca_start = tz.localize(
                        datetime.combine(
                            rec.explanation_date,
                            time(int(hour_from), int((hour_from % 1) * 60)),
                        )
                    )
                    ca_end = tz.localize(
                        datetime.combine(
                            rec.explanation_date,
                            time(int(hour_to), int((hour_to % 1) * 60)),
                        )
                    )

                    actual_start = max(check_in_local, ca_start)
                    actual_end = min(check_out_local, ca_end)

                    worked_minutes = rec._subtract_leave_minutes(
                        actual_start, actual_end, leave_intervals
                    )
                    worked_minutes = max(worked_minutes - break_minutes, 0.0)
                    # worked_minutes = max((actual_end - actual_start).total_seconds() / 60.0, 0.0) - break_minutes
                    # worked_minutes = max(worked_minutes, 0.0)
                    total_worked_minutes += worked_minutes

            if full_day:
                total_actual_work_ratio = (
                    min(
                        (total_worked_minutes + rec.move_time_in_work * 60)
                        / (total_required_minutes - child_minutes),
                        1.0,
                    )
                    if total_required_minutes - child_minutes > 0
                    else 0.0
                )
            else:
                total_actual_work_ratio = (
                    min(
                        (total_worked_minutes + rec.move_time_in_work * 60)
                        / (total_required_minutes - child_minutes / 2),
                        0.5,
                    )
                    if total_required_minutes - child_minutes > 0
                    else 0.0
                )

            rec.explanation_work = number_work * round(total_actual_work_ratio, 3)

    def _split_interval(self, start_dt, end_dt, tz):
        if not start_dt or not end_dt or end_dt <= start_dt:
            return 0.0, 0.0
        start_local = start_dt.astimezone(tz)
        end_local = end_dt.astimezone(tz)
        total_hours = (end_local - start_local).total_seconds() / 3600.0
        if self.work_time_from is None or self.work_time_to is None:
            return 0.0, max(total_hours, 0.0)
        work_start_naive = datetime.combine(
            start_local.date(), datetime.min.time()
        ) + timedelta(hours=self.work_time_from)
        work_end_naive = datetime.combine(
            start_local.date(), datetime.min.time()
        ) + timedelta(hours=self.work_time_to)
        work_start = tz.localize(work_start_naive)
        work_end = tz.localize(work_end_naive)
        interval_start = max(start_local, work_start)
        interval_end = min(end_local, work_end)
        in_work_hours = 0.0
        if interval_start < interval_end:
            in_work_hours = (interval_end - interval_start).total_seconds() / 3600.0
        out_work_hours = total_hours - in_work_hours
        return in_work_hours, out_work_hours

    @api.depends(
        "arrive_start_time",
        "arrive_end_time",
        "leave_start_time",
        "leave_end_time",
        "work_time_from",
        "work_time_to",
    )
    def compute_move_time(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            i1, o1 = rec._split_interval(rec.arrive_start_time, rec.arrive_end_time, tz)
            i2, o2 = rec._split_interval(rec.leave_start_time, rec.leave_end_time, tz)
            in_work = i1 + i2
            out_work = o1 + o2
            total = in_work + out_work
            rec.move_time = round(total, 3) if total > 0 else 0.0
            rec.move_time_in_work = round(in_work, 3)
            rec.move_time_out_work = round(out_work, 3)

    @api.depends(
        "employee_id", "employee_id.area_category_id", "explanation_reason", "day_type"
    )
    def compute_allocation(self):
        for rec in self:
            rec.allocation = False
            # if rec.explanation_reason in ('collaborate', 'opening', 'promotion', 'inventory', 'overtime', 'movement'):
            if rec.employee_id and rec.employee_id.area_category_id:
                for coeff in rec.employee_id.area_category_id.coefficient_ids:
                    if (
                        coeff.overtime_type == rec.explanation_reason
                        and coeff.day_type == rec.day_type
                    ):
                        rec.allocation = coeff.payment_method
                        break

    @api.constrains(
        "arrive_start_time", "arrive_end_time", "leave_start_time", "leave_end_time"
    )
    def _check_move_time_validity(self):
        for rec in self:
            if (
                rec.arrive_start_time
                and rec.arrive_end_time
                and rec.arrive_end_time <= rec.arrive_start_time
            ):
                raise ValidationError(
                    "Thời gian di chuyển đến (Đến) phải lớn hơn đến (Từ)."
                )
            if (
                rec.leave_start_time
                and rec.leave_end_time
                and rec.leave_end_time <= rec.leave_start_time
            ):
                raise ValidationError(
                    "Thời gian di chuyển về (Đến) phải lớn hơn về (Từ)."
                )

    def _inverse_coefficient(self):
        for rec in self:
            rec.coefficient = rec.coefficient

    @api.depends("employee_id", "day_type", "explanation_reason")
    def compute_coefficient(self):
        Overtime = self.env["overtime.coefficient"]
        for rec in self:
            rec.coefficient = 1.0
            rec.number_minutes = 0
            area = rec.employee_id.area_category_id
            overtime_type = rec.explanation_reason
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
                rec.coefficient = coeff.coefficient
                rec.number_minutes = coeff.number_minutes

    @api.depends("explanation_date", "explained_resource_calendar_id")
    def compute_day_type(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        CalendarLeave = self.env["resource.calendar.leaves"]
        for rec in self:
            rec.day_type = False
            if not rec.explanation_date:
                continue

            explain_date = rec.explanation_date
            holidays = CalendarLeave.search([("resource_id", "=", False)])
            holiday_matched = None
            # Tìm bản ghi kỳ nghỉ (leave) thỏa mãn điều kiện thời gian
            for leave in holidays:
                if (
                    leave.date_from.astimezone(tz).date()
                    <= explain_date
                    <= leave.date_to.astimezone(tz).date()
                ):
                    holiday_matched = leave
                    break
            if holiday_matched and (
                not holiday_matched.area_category_ids
                or rec.employee_id.area_category_id.id
                in holiday_matched.area_category_ids.ids
            ):
                rec.day_type = "holiday"
                continue
            calendar = rec.explained_resource_calendar_id
            if not calendar:
                continue

            weekday = rec.explanation_date.weekday()
            filter_func = partial(lambda a, wd: int(a.dayofweek) == wd, wd=weekday)
            attendance = calendar.attendance_ids.filtered(filter_func)

            if not attendance:
                rec.day_type = "week_off"
            else:
                rec.day_type = "normal"

    @api.depends("explanation_date", "explained_resource_calendar_id")
    def compute_work_time_range(self):
        for rec in self:
            rec.work_time_from = 0.0
            rec.work_time_to = 0.0
            calendar = rec.explained_resource_calendar_id
            explanation_date = rec.explanation_date
            if not calendar or not explanation_date:
                continue
            weekday = explanation_date.weekday()
            hour_from_field = f"day_{weekday}_hour_from"
            hour_to_field = f"day_{weekday}_hour_to"
            rec.work_time_from = getattr(calendar, hour_from_field, 0.0)
            rec.work_time_to = getattr(calendar, hour_to_field, 0.0)

    @api.depends(
        "explained_check_in",
        "explained_check_out",
        "explained_resource_calendar_id",
        "work_time_from",
        "work_time_to",
        "day_type",
        "explanation_date",
    )
    def compute_late_early_minutes(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.late_minutes = 0
            rec.early_leave_minutes = 0
            if rec.explanation_reason in (
                "collaborate",
                "opening",
                "promotion",
                "inventory",
            ):
                continue

            calendar = rec.explained_resource_calendar_id
            if not calendar or rec.dayofweek is None:
                continue
            weekday = int(rec.dayofweek)
            day_hours_map = {
                0: calendar.day_0_hours_work,
                1: calendar.day_1_hours_work,
                2: calendar.day_2_hours_work,
                3: calendar.day_3_hours_work,
                4: calendar.day_4_hours_work,
                5: calendar.day_5_hours_work,
                6: calendar.day_6_hours_work,
            }
            standard_work = day_hours_map.get(weekday, 0.0)
            if rec.explanation_work == standard_work:
                continue

            if not (
                rec.explained_check_in
                and rec.explained_check_out
                and rec.explanation_date
                and rec.work_time_from is not None
                and rec.work_time_to is not None
            ):
                continue
            try:
                explained_check_in = pytz.utc.localize(
                    rec.explained_check_in
                ).astimezone(tz)
                explained_check_out = pytz.utc.localize(
                    rec.explained_check_out
                ).astimezone(tz)
                start_hour = int(rec.work_time_from)
                start_minute = int((rec.work_time_from - start_hour) * 60)
                end_hour = int(rec.work_time_to)
                end_minute = int((rec.work_time_to - end_hour) * 60)

                standard_start = tz.localize(
                    datetime.combine(
                        rec.explanation_date, time(hour=start_hour, minute=start_minute)
                    )
                )
                standard_end = tz.localize(
                    datetime.combine(
                        rec.explanation_date, time(hour=end_hour, minute=end_minute)
                    )
                )

                flexible_hour = (
                    rec.explained_resource_calendar_id.flexible_attendance or 0.0
                )
                flex_latest_start = standard_start + timedelta(hours=flexible_hour)
                flex_latest_end = standard_end + timedelta(hours=flexible_hour)

                if explained_check_in < standard_start:
                    actual_start = standard_start
                    actual_end = standard_end
                elif explained_check_in <= flex_latest_start:
                    delta = explained_check_in - standard_start
                    actual_start = standard_start + delta
                    actual_end = standard_end + delta
                else:
                    actual_start = flex_latest_start
                    actual_end = flex_latest_end

                if explained_check_in > actual_start:
                    rec.late_minutes = round(
                        (explained_check_in - actual_start).total_seconds() / 60
                    )
                if explained_check_out < actual_end:
                    rec.early_leave_minutes = round(
                        (actual_end - explained_check_out).total_seconds() / 60
                    )
            except Exception:
                continue

    @api.depends("overtime_hours", "coefficient")
    def compute_overtime_hours_convert(self):
        for rec in self:
            if rec.overtime_hours and rec.coefficient:
                rec.overtime_hours_convert = rec.overtime_hours * rec.coefficient
            else:
                rec.overtime_hours_convert = 0.0

    @api.depends("overtime_hours", "move_time_out_work")
    def compute_timeoff_hours(self):
        for rec in self:
            rec.timeoff_hours = rec.overtime_hours + rec.move_time_out_work

    @api.depends(
        "state", "allocation", "coefficient", "overtime_hours", "move_time_out_work"
    )
    def compute_salary_hours(self):
        for rec in self:
            rec.salary_hours = 0.0
            rec.allocated_buffer_hours = 0.0
            rec.move_time_in_salary = 0
            if rec.allocation == "leave":
                rec.allocated_buffer_hours = (
                    rec.overtime_hours * rec.coefficient + rec.move_time_out_work
                )
            elif rec.allocation == "salary":
                rec.salary_hours = rec.overtime_hours
                rec.move_time_in_salary = rec.move_time_out_work
            elif rec.allocation == "attendance":
                continue
            elif rec.allocation == "other":
                max_limit = (
                    rec.employee_id.area_category_id.minimum_allocation_hours
                    if rec.employee_id.area_category_id
                    else 0.0
                )
                first_day = rec.explanation_date.replace(day=1)
                used_salary_hours = sum(
                    self.env["hr.attendance"]
                    .search(
                        [
                            ("employee_id", "=", rec.employee_id.id),
                            ("attendance_date", ">=", first_day),
                            ("attendance_date", "<", rec.explanation_date),
                        ]
                    )
                    .mapped("salary_hours")
                )
                remaining_limit = max(0.0, max_limit - used_salary_hours)
                rec.salary_hours = min(remaining_limit, rec.overtime_hours)
                # số giờ còn lại có thể phân bổ lương (remaining_limit - rec.salary_hours)
                rec.move_time_in_salary = min(
                    (remaining_limit - rec.salary_hours), rec.move_time_out_work
                )
                # tổng giờ phân bổ nghỉ bù = số giờ tăng ca phân bổ nghỉ bù (overtime_hours - salary_hours) * hệ số + giờ di chuyển ngoài giờ làm việc - giờ di chuyển phân bổ lương
                rec.allocated_buffer_hours = (
                    rec.overtime_hours - rec.salary_hours
                ) * rec.coefficient + (rec.move_time_out_work - rec.move_time_in_salary)

    @api.onchange("actual_resource_calendar_id")
    def onchange_actual_resource_calendar_id(self):
        if self.actual_resource_calendar_id and self.state == "draft":
            self.explained_resource_calendar_id = self.actual_resource_calendar_id

    @api.depends("employee_id", "explanation_date")
    def compute_actual_resource_calendar_id(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.actual_resource_calendar_id = False
            if not rec.employee_id or not rec.explanation_date:
                continue

            employee = rec.employee_id
            day = rec.explanation_date.day
            month = str(rec.explanation_date.month)
            year = rec.explanation_date.year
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
                datetime.combine(rec.explanation_date, datetime.min.time())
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
            if calendar:
                rec.actual_resource_calendar_id = (
                    calendar.calendar_id
                    if hasattr(calendar, "calendar_id") and calendar.calendar_id
                    else calendar
                )

    @api.depends("employee_id", "explanation_date")
    def compute_attendance_id(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.attendance_id = False
            if not rec.employee_id or not rec.explanation_date:
                continue

            local_start = tz.localize(datetime.combine(rec.explanation_date, time.min))
            local_end = tz.localize(datetime.combine(rec.explanation_date, time.max))
            utc_start = local_start.astimezone(pytz.utc)
            utc_end = local_end.astimezone(pytz.utc)

            attendance = self.env["hr.attendance"].search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("check_in", ">=", utc_start),
                    ("check_in", "<=", utc_end),
                ],
                limit=1,
                order="check_in desc",
            )

            if attendance:
                rec.attendance_id = attendance

    @api.model_create_multi
    def create(self, vals_list):
        sequence_code = "hr.attendance.explanation"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"GTC/{current_year}/0000"
        return super().create(vals_list)
        # records.write({})

    def cancel(self):
        self.write({"state": "cancel"})
        # self.attendance_id._action_recompute_fields()

    def back_to_draft(self):
        for rec in self:
            rec.draft()

    @api.depends("employee_id", "explanation_date")
    def compute_check_in_out(self):

        MachineAttendance = self.env["zk.machine.attendance"]
        local_tz = pytz.timezone("Asia/Ho_Chi_Minh")

        for rec in self:
            rec.actual_check_in = False
            rec.actual_check_out = False

            if not rec.employee_id or not rec.explanation_date:
                continue

            # Xác định khoảng ngày theo timezone VN
            start_local = local_tz.localize(
                datetime.combine(rec.explanation_date, time.min)
            )
            end_local = local_tz.localize(
                datetime.combine(rec.explanation_date, time.max)
            )
            start_utc = start_local.astimezone(pytz.utc)
            end_utc = end_local.astimezone(pytz.utc)

            # Lấy dữ liệu chấm công raw
            raw_att = MachineAttendance.search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("punching_time", ">=", start_utc),
                    ("punching_time", "<=", end_utc),
                ],
                order="punching_time asc",
            )

            if raw_att:
                rec.actual_check_in = raw_att[0].punching_time
                rec.actual_check_out = raw_att[-1].punching_time

    def update_check_in_out_attendance(self):
        MachineAttendance = self.env["zk.machine.attendance"]

        local_tz = pytz.timezone("Asia/Ho_Chi_Minh")

        for rec in self:
            if rec.attendance_id and rec.employee_id and rec.explanation_date:
                # Xác định khoảng ngày theo timezone VN
                start_local = local_tz.localize(
                    datetime.combine(rec.explanation_date, time.min)
                )
                end_local = local_tz.localize(
                    datetime.combine(rec.explanation_date, time.max)
                )
                start_utc = start_local.astimezone(pytz.utc)
                end_utc = end_local.astimezone(pytz.utc)

                # Lấy dữ liệu chấm công raw
                raw_att = MachineAttendance.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("punching_time", ">=", start_utc),
                        ("punching_time", "<=", end_utc),
                    ],
                    order="punching_time asc",
                )

                if raw_att:
                    check_in = raw_att[0].punching_time.replace(second=0, microsecond=0)
                    check_out = raw_att[-1].punching_time.replace(
                        second=0, microsecond=0
                    )
                    rec.attendance_id.write(
                        {
                            "check_in": check_in,
                            "check_out": check_out,
                        }
                    )

    def update_att_move_time_out_work(self):
        """Dùng để cập nhật lại thời gian di chuyển ngoài ca cho các attendance"""
        explanations = self.env["hr.attendance.explanation"].search(
            [("state", "=", "approved")]
        )
        for rec in explanations:
            if rec.attendance_id:
                rec.attendance_id.write(
                    {
                        "move_overtime_hours": rec.move_time_out_work,
                    }
                )

    def write_or_create_attendance(self):
        if self.explained_check_in and self.explained_check_out:
            self.compute_attendance_id()
            if self.attendance_id:
                vals = {
                    "check_in": self.explained_check_in,
                    "check_out": self.explained_check_out,
                    "actual_resource_calendar_id": self.explained_resource_calendar_id.id,
                    "move_overtime_hours": self.move_time_out_work,
                    "salary_hours": self.salary_hours,
                }
                self.attendance_id.write(vals)
            else:
                vals = {
                    "employee_id": self.employee_id.id,
                    "check_in": self.explained_check_in,
                    "check_out": self.explained_check_out,
                    "actual_resource_calendar_id": self.explained_resource_calendar_id.id,
                    "move_overtime_hours": self.move_time_out_work,
                    "salary_hours": self.salary_hours,
                }
                attendance = self.env["hr.attendance"].create(vals)
                self.attendance_id = attendance.id
        else:
            if self.attendance_id:
                vals = {
                    "actual_resource_calendar_id": self.explained_resource_calendar_id.id,
                    "move_overtime_hours": self.move_time_out_work,
                    "salary_hours": self.salary_hours,
                }

                self.attendance_id.write(vals)
            else:
                tz = pytz.timezone("Asia/Ho_Chi_Minh")
                local_dt = tz.localize(
                    datetime.combine(self.explanation_date, datetime.min.time())
                )
                utc_dt = local_dt.astimezone(pytz.UTC).replace(tzinfo=None)
                vals = {
                    "employee_id": self.employee_id.id,
                    "check_in": utc_dt,
                    "check_out": utc_dt,
                    "move_overtime_hours": self.move_time_out_work,
                    "salary_hours": self.salary_hours,
                }
                attendance = self.env["hr.attendance"].create(vals)
                self.attendance_id = attendance.id

    def create_attendance_move_time(self):
        """dùng để tạo attendance ghi nhận công di chuyển khi k có check in/out"""
        explanations = self.env["hr.attendance.explanation"].search(
            [
                ("state", "=", "approved"),
                ("explained_check_in", "=", False),
                ("attendance_id", "=", False),
            ]
        )
        for rec in explanations:
            rec.write_or_create_attendance()

    def _get_month_range(self, exp_date):
        start = exp_date.replace(day=1)
        end = (
            start.replace(year=start.year + 1, month=1)
            if start.month == 12
            else start.replace(month=start.month + 1)
        )
        return start, end

    def create_allocation_one(self):
        explanations = self.env["hr.attendance.explanation"].search(
            [("state", "=", "approved")]
        )
        for rec in explanations:
            rec.create_allocation()

    def draft(self):
        if self.state == "approved":
            self.update_check_in_out_attendance()
            if self.allocation_id:
                number_of_days = (
                    self.allocation_id.number_of_days - self.days_nb_allocated
                )
                self.allocation_id.number_of_days = number_of_days
        self.write({"state": "draft"})

    def admin_approve(self):
        if not self.env.user.has_group("base.group_system"):
            return
        to_approve = self.filtered(lambda r: r.state in ("draft", "waiting"))
        to_approve.sudo().with_context(approval_ignore_write_check=True).write(
            {"state": "approved"}
        )

    def admin_approval_submit(self):
        for rec in self:
            if rec.state != "draft":
                continue
            rec.approval_submit()

    def write(self, vals):
        res = super().write(vals)
        for rec in self:
            if vals.get("state") == "approved":
                rec.write_or_create_attendance()
                # rec.create_allocation()
        return res

    def set_approve(self):
        self.state = "approved"

    # hàm tính lại công nghỉ lễ cho giải trình công và chấm công
    def recompute_holiday_attendance_and_explanation(self):
        explanations = self.env["hr.attendance.explanation"].search(
            [("state", "=", "approved"), ("day_type", "=", "holiday")]
        )
        for rec in explanations:
            rec.compute_is_holiday()
            rec.attendance_id.compute_is_holiday()

    def action_recompute_fields(self):
        self.compute_check_in_out()
        self.compute_day_type()
        self.compute_actual_resource_calendar_id()
        self.compute_attendance_id()
        self.compute_move_time()
        self.compute_coefficient()
        self.compute_work_time_range()
        self.compute_is_holiday()
        self.compute_actual_work()
        self.compute_explanation_work()
        self.compute_late_early_minutes()
        self.compute_overtime_hours_convert()
        self.compute_timeoff_hours()
        self.compute_allocation()
        self.compute_salary_hours()
        # for rec in self:
        #     rec.write_or_create_attendance()

    # hàm cập nhật lại công thực tế giải trình công
    def compute_all_actual_work(self):
        explanations = self.env["hr.attendance.explanation"].search(
            [("state", "=", "approved")]
        )
        for exp in explanations:
            exp.compute_actual_work()
        self.env.cr.commit()

    def compute_all_explanation(self):
        explanations = self.env["hr.attendance.explanation"].search(
            [("state", "=", "approved")]
        )
        BATCH_SIZE = 500
        count = 0

        for exp in explanations:
            exp.compute_actual_work()
            exp.compute_explanation_work()
            exp.write_or_create_attendance()
            count += 1
            if count % BATCH_SIZE == 0:
                self.env.cr.commit()
        self.env.cr.commit()

    def unlink(self):
        for record in self:
            if record.state != "draft":
                raise ValidationError(
                    _("Chỉ được phép xóa phiếu ở trạng thái Dự thảo!")
                )
        return super().unlink()

    def recompute_attendance_explain_and_attendance(self):
        explanations = self.env["hr.attendance.explanation"].search(
            [("state", "=", "approved")]
        )
        for rec in explanations:
            rec.action_recompute_fields()
            rec.attendance_id._action_recompute_fields()

    @api.model
    def get_attendance_explanation_approval_progress(self, **kwargs):
        """
        API Mobile: Lấy tiến trình phê duyệt của một bản ghi giải trình công
        """
        explanation_id = kwargs.get("id", 0)
        if not explanation_id:
            return {"error": "Thiếu ID giải trình công."}
        explanation = self.browse(int(explanation_id))
        if not explanation.exists():
            return {"error": f"Không tìm thấy bản ghi với ID: {explanation_id}"}

        approval_steps = []
        for progress in explanation.x_approval_progress_ids:
            step_info = {
                "step_approval_id": progress.step_approval_id.id or 0,
                "step_approval_name": progress.step_approval_id.name or "",
                "approve_user_id": progress.approve_user_id.id or 0,
                "approval_user_name": progress.approve_user_id.name or "",
                "description": progress.description or "",
            }
            approval_steps.append(step_info)
        return {"next_step_data": {}, "approval_steps": approval_steps}

    @api.model
    def get_attendance_explanation_details(self, **kwargs):
        explanation_id = kwargs.get("explanation_id", 0)
        if not explanation_id:
            raise ValidationError("Thiếu ID giải trình công.")
        explanations = self.browse(explanation_id)
        if not explanations.exists():
            raise UserError(
                f"Không tìm thấy bản ghi Giải trình công với ID: {explanation_id}."
            )
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_reason = self.fields_get(["explanation_reason"])["explanation_reason"]
        selection_dict_reason = dict(field_reason["selection"])
        field_day_type = self.fields_get(["day_type"])["day_type"]
        selection_dict_day_type = dict(field_day_type["selection"])
        field_allocation = self.fields_get(["allocation"])["allocation"]
        selection_dict_allocation = dict(field_allocation["selection"])
        result = []
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        for rec in explanations:
            attachments = explanations.evidence_attachment
            result_files = []
            for att in attachments:
                # att.write({'public': True})
                result_files.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "download_url": f"{base_url}/web/content/{att.id}",
                        # 'download_url': f"{base_url}/recheck/image/{att.id}"
                    }
                )
            buttons = []
            if rec.state == "draft":
                buttons.append("cancel")
            if rec.state in ("refused", "cancel"):
                buttons.append("draft")
            if rec.x_approval_btn == 4:
                buttons.append("approval_submit")
            if rec.x_approval_btn in (1, 2):
                buttons.append("approval_accept")
            if rec.x_approval_btn in (1, 3):
                buttons.append("approval_reject")

            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name
                    if rec.employee_id.name
                    else "",
                    "employee_code": rec.employee_id.employee_code
                    if rec.employee_id.employee_code
                    else "",
                    "division_name": rec.employee_id.division_id.name
                    if rec.employee_id.division_id
                    else "",
                    "department_name": rec.employee_id.department_id.name
                    if rec.employee_id.department_id
                    else "",
                    "group_name": rec.employee_id.group_id.name
                    if rec.employee_id.group_id
                    else "",
                    "job_name": rec.employee_id.job_id.name
                    if rec.employee_id.job_id
                    else "",
                    "explanation_reason": rec.explanation_reason,
                    "explanation_reason_label": selection_dict_reason.get(
                        rec.explanation_reason, ""
                    ),
                    "exp_name": rec.exp_name,
                    "explanation_date": rec.explanation_date,
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "is_trial_day": rec.is_trial_day,
                    "day_type": rec.day_type if rec.day_type else "",
                    "day_type_label": selection_dict_day_type.get(rec.day_type, ""),
                    "allocation": rec.allocation if rec.allocation else "",
                    "allocation_label": selection_dict_allocation.get(
                        rec.allocation, ""
                    ),
                    "actual_resource_calendar_id": rec.actual_resource_calendar_id.id
                    if rec.actual_resource_calendar_id
                    else 0,
                    "actual_resource_calendar_name": rec.actual_resource_calendar_id.display_name
                    if rec.actual_resource_calendar_id
                    else "",
                    "actual_check_in": self.to_vn_datetime(rec.actual_check_in),
                    "actual_check_out": self.to_vn_datetime(rec.actual_check_out),
                    "actual_work": rec.actual_work if rec.actual_work else 0,
                    "explained_resource_calendar_id": rec.explained_resource_calendar_id.id
                    if rec.explained_resource_calendar_id
                    else 0,
                    "explained_resource_calendar_name": rec.explained_resource_calendar_id.display_name
                    if rec.explained_resource_calendar_id
                    else "",
                    "work_time_from": rec.work_time_from if rec.work_time_from else 0,
                    "work_time_to": rec.work_time_to if rec.work_time_to else 0,
                    "arrive_start_time": self.to_vn_datetime(rec.arrive_start_time),
                    "arrive_end_time": self.to_vn_datetime(rec.arrive_end_time),
                    "leave_start_time": self.to_vn_datetime(rec.leave_start_time),
                    "leave_end_time": self.to_vn_datetime(rec.leave_end_time),
                    "move_time_in_work": rec.move_time_in_work
                    if rec.move_time_in_work
                    else 0,
                    "move_time_out_work": rec.move_time_out_work
                    if rec.move_time_out_work
                    else 0,
                    "move_time": rec.move_time if rec.move_time else 0,
                    "explained_check_in": self.to_vn_datetime(rec.explained_check_in),
                    "explained_check_out": self.to_vn_datetime(rec.explained_check_out),
                    "explanation_work": rec.explanation_work
                    if rec.explanation_work
                    else 0,
                    "is_missing_check": rec.is_missing_check
                    if rec.is_missing_check
                    else False,
                    "late_or_early": rec.late_or_early if rec.late_or_early else False,
                    "late": rec.late if rec.late else False,
                    "early": rec.early if rec.early else False,
                    "address_explanation_ids": [
                        (addr.id, addr.name) for addr in rec.address_explanation_ids
                    ],
                    "work_address": rec.work_address if rec.work_address else "",
                    "late_minutes": rec.late_minutes if rec.late_minutes else 0,
                    "early_leave_minutes": rec.early_leave_minutes
                    if rec.early_leave_minutes
                    else 0,
                    "overtime_first_start": self.to_vn_datetime(
                        rec.overtime_first_start
                    ),
                    "overtime_first_end": self.to_vn_datetime(rec.overtime_first_end),
                    "overtime_second_start": self.to_vn_datetime(
                        rec.overtime_second_start
                    ),
                    "overtime_second_end": self.to_vn_datetime(rec.overtime_second_end),
                    "hours_of_break": rec.hours_of_break if rec.hours_of_break else 0,
                    "number_minutes": rec.number_minutes if rec.number_minutes else 0,
                    "coefficient": rec.coefficient if rec.coefficient else 0,
                    "overtime_hours": rec.overtime_hours if rec.overtime_hours else 0,
                    "overtime_hours_convert": rec.overtime_hours_convert
                    if rec.overtime_hours_convert
                    else 0,
                    "is_holiday": rec.is_holiday if rec.is_holiday else 0,
                    "timeoff_hours": rec.timeoff_hours if rec.timeoff_hours else 0,
                    "allocated_buffer_hours": rec.allocated_buffer_hours
                    if rec.allocated_buffer_hours
                    else 0,
                    "salary_hours": rec.salary_hours if rec.salary_hours else 0,
                    "move_time_in_salary": rec.move_time_in_salary
                    if rec.move_time_in_salary
                    else 0,
                    "buttons": buttons,
                    "x_approval_btn": rec.x_approval_btn if rec.x_approval_btn else 0,
                    "files": result_files,
                    "reject_reason": rec.reject_reason if rec.reject_reason else "",
                }
            )
        return {"records": result}

    @api.model
    def get_create_date_infor(self, **kwargs):
        """
        API trả về thông tin cơ bản về người tạo và ngày tạo của gtc.
        """
        rec_id = kwargs.get("rec_id")
        if not rec_id:
            return {"error": "Thiếu ID giải trình công"}
        rec = self.sudo().browse(int(rec_id))
        if not rec.exists():
            return {"error": "Không tìm thấy giải trình công"}
        message = f"Bản ghi được tạo bởi {rec.create_uid.name} vào lúc {self.to_vn_datetime(rec.create_date)}."
        return {
            "id": rec.id,
            "name": rec.name,
            "creator_id": rec.create_uid.id,
            "creator_name": rec.create_uid.name,
            "create_date": self.to_vn_datetime(rec.create_date),
            "message": message,
        }

    @api.model
    def get_attendance_explanation(self, **kwargs):
        """
        API mobile gọi để lấy danh sách giải trình công.
        """
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        state = kwargs.get("state")
        filter_employee_id = kwargs.get("employee_id")
        approve_hr_attendance_explanation = kwargs.get(
            "approve_hr_attendance_explanation", False
        )
        domain = []
        if not approve_hr_attendance_explanation:
            domain.append(("employee_id", "=", employee.id))
        else:
            visible_employee_ids = (
                self.env["hr.employee"].search([("id", "!=", employee.id)]).ids
            )
            domain.append(("employee_id", "in", visible_employee_ids))
            if filter_employee_id:
                domain.append(("employee_id", "=", int(filter_employee_id)))
        if date_from:
            domain.append(("explanation_date", ">=", date_from))
        if date_to:
            domain.append(("explanation_date", "<=", date_to))
        if state:
            domain.append(("state", "=", state))
        need_approval = kwargs.get("need_approval", False)
        if need_approval:
            domain.append(("x_current_approver_ids", "in", [user_id]))

        explanations = self.search(
            domain, offset=offset, limit=limit, order="explanation_date desc"
        )
        total_count = self.search_count(domain)
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_reason = self.fields_get(["explanation_reason"])["explanation_reason"]
        selection_dict_reason = dict(field_reason["selection"])
        result = []

        for rec in explanations.sudo():
            next_step_data = {}
            current_progress = rec.x_approval_progress_ids.filtered(
                lambda p: p.progress_check
            )
            if current_progress:
                progress = current_progress[0]
                template = progress.approval_template_id
                current_stage_id = progress.step_approval_id.id
                if template and template.stages:
                    target_stage = template.stages.filtered(
                        lambda s, curr_id=current_stage_id: s.stage_id.id == curr_id
                    )
                    if target_stage:
                        stage_config = target_stage[0]
                        next_step_data = {
                            "next_step_id": stage_config.stage_id.id or 0,
                            "next_step_name": stage_config.stage_id.name or "",
                            "next_description": stage_config.description or "",
                        }
            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name,
                    "employee_code": rec.employee_id.employee_code,
                    "explanation_date": rec.explanation_date,
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "explanation_reason": rec.explanation_reason,
                    "explanation_reason_label": selection_dict_reason.get(
                        rec.explanation_reason, ""
                    ),
                    "next_step_data": next_step_data,
                }
            )
        return {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result,
        }

    @api.model
    def get_infor_explanation_reason(self):
        field_reason = self.fields_get(["explanation_reason"])["explanation_reason"]
        selection_dict_reason = dict(field_reason["selection"])
        result = []
        for key, value in selection_dict_reason.items():
            result.append(
                {
                    "key": key,
                    "value": value,
                }
            )
        return result

    @api.model
    def get_infor_day_type(self):
        field_day_type = self.fields_get(["day_type"])["day_type"]
        selection_dict_day_type = dict(field_day_type["selection"])
        result = []
        for key, value in selection_dict_day_type.items():
            result.append(
                {
                    "key": key,
                    "value": value,
                }
            )
        return result

    @api.model
    def get_infor_allocation(self):
        field_allocation = self.fields_get(["allocation"])["allocation"]
        selection_dict_allocation = dict(field_allocation["selection"])
        result = []
        for key, value in selection_dict_allocation.items():
            result.append(
                {
                    "key": key,
                    "value": value,
                }
            )
        return result

    @api.model
    def create_or_update_explanation(self, **kwargs):
        """
        API Mobile: tạo/cập nhật giải trình thực, và đẩy vào phê duyệt.
        """
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        vals = kwargs.copy()
        rec_id = vals.get("id")
        try:
            if not rec_id or rec_id == 0:
                if "employee_id" not in vals:
                    vals["employee_id"] = employee.id
                rec = self.sudo().create(vals)
                # rec.approval_submit()
            else:
                existing = self.browse(rec_id)
                if existing:
                    if "id" in vals:
                        vals.pop("id")
                    # if existing.state not in ('draft', 'waiting'):
                    #     raise ValidationError("Chỉ có thể cập nhật giải trình ở trạng thái Dự thảo hoặc Chờ duyệt.")
                    existing.sudo().write(vals)
                    rec = existing
                else:
                    raise ValidationError(
                        f"Không tồn tại giải trình công với ID {rec_id}."
                    )
        except Exception as exc:

            raise ValidationError("Lỗi khi tạo hoặc cập nhật giải trình công.") from exc

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def app_approval_submit(self, **kwargs):
        """
        API Mobile: Trình duyệt giải trình công
        """
        vals = kwargs.copy()
        rec_id = vals.get('id')
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")
        explanation = self.sudo().browse(rec_id)
        if not explanation.exists():
            raise ValidationError("Không tồn tại giải trình công với ID %s." % rec_id)
        if explanation.state != 'draft':
            raise ValidationError("Chỉ có thể trình duyệt giải trình công đang ở trạng thái Nháp.")
        explanation.approval_submit()
        self.env.invalidate_all()

        return {
            "id": explanation.id,
            "state": explanation.state,
            "name": explanation.name,
        }


    @api.model
    def app_delete_hr_attendance_explanation(self, **kwargs):
        rec_id = kwargs.get("id", 0)
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")
        rec = self.browse(rec_id)
        if not rec.exists():
            raise UserError(f"Không tìm thấy giải trình công với ID: {rec_id}.")
        try:
            rec.unlink()
        except Exception as e:
            raise ValidationError(
                f"Không thể xóa giải trình công. Lỗi: {str(e)}"
            ) from e

        return {"status": "success", "message": "Xóa giải trình công thành công."}

    @api.model
    def app_approval_submit(self, **kwargs):
        """
        API Mobile: Trình duyệt giải trình công
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")

        leave = self.sudo().browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại giải trình công với ID {rec_id}.")
        if leave.state != "draft":
            raise ValidationError("Không thể Trình duyệt đơn này.")
        leave.approval_submit()
        self.env.invalidate_all()

        return {
            "id": leave.id,
            "state": leave.state,
            "name": leave.name,
        }

    @api.model
    def app_approval_accept(self, **kwargs):
        """
        API Mobile: Duyệt giải trình công
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")

        explanation = self.sudo().browse(rec_id)
        if not explanation:
            raise ValidationError(f"Không tồn tại giải trình công với ID {rec_id}.")
        if explanation.state != "waiting":
            raise ValidationError(
                "Chỉ có thể duyệt giải trình công ở trạng thái Chờ duyệt."
            )
        explanation.approval_accept()
        self.env.invalidate_all()

        return {
            "id": explanation.id,
            "state": explanation.state,
            "name": explanation.name,
        }

    @api.model
    def app_approval_reject(self, **kwargs):
        """
        API Mobile: Từ chối giải trình công
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")
        explanation = self.sudo().browse(rec_id)
        if not explanation:
            raise ValidationError(f"Không tồn tại giải trình công với ID {rec_id}.")
        if explanation.state != "waiting":
            raise ValidationError(
                "Chỉ có thể từ chối giải trình công ở trạng thái Chờ duyệt."
            )
        explanation.approval_reject()
        self.env.invalidate_all()

        return {
            "id": explanation.id,
            "state": explanation.state,
            "name": explanation.name,
        }

    @api.model
    def app_cancel(self, **kwargs):
        """
        API Mobile: Hủy giải trình công
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")
        explanation = self.sudo().browse(rec_id)
        if not explanation:
            raise ValidationError(f"Không tồn tại giải trình công với ID {rec_id}.")
        if explanation.state == "approved":
            raise ValidationError(
                "Chỉ có thể hủy giải trình công khác trạng thái Đã duyệt."
            )
        explanation.sudo().cancel()
        self.env.invalidate_all()

        return {
            "id": explanation.id,
            "state": explanation.state,
            "name": explanation.name,
        }

    @api.model
    def app_draft(self, **kwargs):
        """
        API Mobile: Chuyển giải trình công về trạng thái Dự thảo
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID giải trình công.")
        explanation = self.sudo().browse(rec_id)
        if not explanation:
            raise ValidationError(f"Không tồn tại giải trình công với ID {rec_id}.")

        explanation.draft()
        self.env.invalidate_all()

        return {
            "id": explanation.id,
            "state": explanation.state,
            "name": explanation.name,
        }

    @api.model
    def attach_files(self, explanation_id, file_data_list):
        """
        [RPC function] Nhận ID và danh sách file từ API.

        :param explanation_id: ID của bản ghi giải trình (int).
        :param file_data_list: Danh sách dictionary chứa file Base64.
        :param kwargs: Nhận context hoặc các tham số từ khóa khác từ RPC.
        :return: Danh sách ID của attachment đã tạo.
        """
        if not explanation_id or not file_data_list:
            return []
        record = self.browse(explanation_id)
        if not record.exists():
            raise UserError(
                f"Không tìm thấy bản ghi Giải trình công với ID: {explanation_id}."
            )
        if record.state not in ("draft", "waiting"):
            raise UserError(
                "Chỉ có thể thêm bằng chứng vào phiếu ở trạng thái Dự thảo hoặc Chờ duyệt."
            )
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
                        "res_model": self._name,
                        "res_id": record.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(f"Lỗi khi tạo attachment cho file {filename}: {e}")
        if new_attachment_ids:
            current_attachments = record.evidence_attachment.ids
            record.write(
                {
                    "evidence_attachment": [
                        (6, 0, current_attachments + new_attachment_ids)
                    ]
                }
            )

        return new_attachment_ids

    @api.model
    def delete_explanation_file(self, **kwargs):
        """
        Xóa file bằng chứng của giải trình công.
        Yêu cầu:
        - explanation_id
        - attachment_id
        """
        explanation_id = kwargs.get("explanation_id")
        attachment_id = kwargs.get("attachment_id")

        if not explanation_id or not attachment_id:
            return {
                "success": False,
                "message": "Thiếu explanation_id hoặc attachment_id",
            }

        explanation = self.browse(explanation_id)

        if not explanation.exists():
            return {
                "success": False,
                "message": f"Không tìm thấy giải trình ID {explanation_id}",
            }
        # if explanation.state != 'waiting':
        #     return {
        #         "success": False,
        #         "message": "Chỉ được phép xóa file khi phiếu đang ở trạng thái 'Chờ duyệt'."
        #     }

        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}

        if attachment.id not in explanation.evidence_attachment.ids:
            return {
                "success": False,
                "message": "File không thuộc phiếu giải trình này. Không thể xóa.",
            }
        try:
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa file ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}
