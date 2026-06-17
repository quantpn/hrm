# pylint: disable=too-many-nested-blocks
from odoo.tools import float_round
from odoo import fields, models, api, exceptions, _
from odoo.tools import format_datetime, format_time
from datetime import datetime, time, date, timedelta
import pytz
from functools import partial
from collections import defaultdict
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import calendar as calendar_lib


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    employee_code = fields.Char(
        related="employee_id.employee_code", string="Employee Code"
    )
    old_employee_code = fields.Char(
        string="Old Employee Code", related="employee_id.old_employee_code", store=False
    )
    note = fields.Text(string="Note")
    hr_change_shift_id = fields.Many2one("hr.change.shift", string="Change shift")
    checkin_check = fields.Float(
        "Time checkin", compute="_compute_time_compare", store=True
    )
    checkout_check = fields.Float(
        "Time checkout", compute="_compute_time_compare", store=True
    )
    checkin_ref = fields.Float(
        "Time checkin ref", compute="_compute_time_compare", store=True
    )
    checkout_morning_ref = fields.Float(
        "Time checkout morning ref", compute="_compute_time_compare", store=True
    )
    checkin_afternoon_ref = fields.Float(
        "Time checkin afternoon ref", compute="_compute_time_compare", store=True
    )
    checkout_ref = fields.Float(
        "Time checkout ref", compute="_compute_time_compare", store=True
    )
    worked_hours_cal = fields.Float(
        string="Worked Hours Cal", compute="_compute_time_compare", store=True
    )
    overtime_cal = fields.Float(
        string="Overtime Cal", compute="_compute_time_compare", store=True
    )
    is_overtime_approved = fields.Boolean(
        string="Overtime Approved", compute="_compute_overtime", store=True
    )
    is_missing_check = fields.Boolean(
        string="Quên chấm công",
        compute="_compute_is_missing_check",
        store=True,
        readonly=False,
    )
    actual_resource_calendar_id = fields.Many2one(
        "resource.calendar",
        string="Ca làm việc thực tế",
        compute="compute_actual_resource_calendar_id",
        store=True,
        readonly=False,
    )
    work_time_from = fields.Float(
        "Làm việc từ", compute="compute_work_time_range", store=True, readonly=False
    )
    work_time_to = fields.Float(
        "Làm việc đến", compute="compute_work_time_range", store=True, readonly=False
    )
    attendance_date = fields.Date(
        string="Ngày chấm công",
        compute="_compute_attendance_date",
        store=True,
        readonly=False,
    )
    leave_ids = fields.One2many("hr.leave", "attendance_id", "Đơn nghỉ phép liên quan")
    late_minutes = fields.Float(
        "Số phút đi muộn", compute="compute_work_day", store=True, readonly=False
    )
    early_leave_minutes = fields.Float(
        "Số phút về sớm", compute="compute_work_day", store=True, readonly=False
    )
    actual_overtime_hours = fields.Float(
        "Giờ tăng ca theo chấm công",
        compute="compute_late_early_minutes",
        store=True,
        readonly=False,
    )
    recog_overtime_hours = fields.Float(
        "Số giờ tăng ca (Thực tế)",
        compute="compute_recog_overtime_hours",
        store=True,
        readonly=False,
    )
    salary_hours = fields.Float(
        string="Số giờ tăng ca phân bổ lương",
        compute="compute_recog_overtime_hours",
        store=True,
        tracking=True,
    )
    overtime_leave_hours = fields.Float(
        string="Số giờ phân bổ nghỉ bù",
        compute="compute_recog_overtime_hours",
        store=True,
        tracking=True,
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
        readonly=False,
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
        compute="compute_day_type",
        store=True,
        readonly=False,
    )
    explanation_ids = fields.One2many(
        "hr.attendance.explanation", "attendance_id", "Giải trình công"
    )
    has_explanation = fields.Boolean(
        "Có giải trình", compute="_compute_has_explanation", store=True, readonly=False
    )
    coefficient = fields.Float(
        "Hệ số", compute="compute_coefficient", store=True, readonly=False
    )
    work_normal = fields.Float(
        "Công ngày thường",
        compute="compute_work_day",
        store=True,
        readonly=False,
        tracking=True,
        digits=(16, 2),
    )
    work_week_off = fields.Float(
        "Số giờ đi làm  nghỉ tuần",
        compute="compute_work_day",
        store=True,
        readonly=False,
    )
    work_holiday = fields.Float(
        "Tỷ lệ công nghỉ lễ", compute="compute_work_day", store=True, readonly=False
    )
    unconverted_ceremony = fields.Float(
        "Công ngày lễ (chưa quy đổi)",
        compute="compute_work_day",
        store=True,
        digits=(16, 2),
    )
    is_holiday = fields.Float(
        "Công Nghỉ lễ",
        compute="compute_is_holiday",
        store=True,
        readonly=False,
        digits=(16, 2),
    )
    work_business = fields.Float(
        "Công công tác", compute="_compute_work_business", store=True, readonly=False
    )
    leave_day = fields.Float(
        "Ngày nghỉ phép",
        compute="compute_leave_day",
        store=True,
        readonly=False,
        help="Số ngày nghỉ phép hôm nay của nhân viên được cập nhật khi có đơn nghỉ phép P được duyệt",
    )
    off_day = fields.Float(
        "Ngày nghỉ chế độ",
        compute="compute_off_day",
        store=True,
        help="Số ngày nghỉ chế độ công ty hôm nay của nhân viên được cập nhật khi có đơn nghỉ phép ('NC', 'NT', 'SN', 'NCC', DL') được duyệt",
    )
    unpaid_day = fields.Float(
        "Ngày nghỉ không lương",
        compute="compute_unpaid_day",
        store=True,
        help="Số ngày nghỉ không lương hôm nay của nhân viên được cập nhật khi có đơn nghỉ phép KL được duyệt",
    )
    sick_day = fields.Float(
        "Nghỉ ốm BHXH",
        compute="compute_sick_maternity_day",
        store=True,
        help="Số ngày nghỉ ốm hôm nay của nhân viên được cập nhật khi có đơn nghỉ phép NO được duyệt",
    )
    maternity_day = fields.Float(
        "Nghỉ thai sản",
        compute="compute_sick_maternity_day",
        store=True,
        help="Số ngày nghỉ thai sản hôm nay của nhân viên được cập nhật khi có đơn nghỉ phép TS được duyệt",
    )
    sick_maternity_day = fields.Float(
        "Nghỉ ốm, tai nạn, thai sản",
        compute="compute_sick_maternity_day",
        store=True,
        readonly=False,
        digits=(16, 2),
    )
    leave_hours_used = fields.Float(
        "Số giờ nghỉ bù đã sử dụng",
        compute="compute_leave_day",
        store=True,
        tracking=True,
        help="Số ngày nghỉ bù hôm nay của nhân viên được cập nhật khi có đơn nghỉ phép NB được duyệt",
        digits=(16, 2),
    )
    leave_work = fields.Float(
        "Công nghỉ bù",
        store=True,
        readonly=False,
        digits=(16, 2),
        tracking=True,
        compute="compute_leave_work",
    )
    convert_overtime_hours = fields.Float(
        "Giờ tăng ca quy đổi",
        compute="compute_recog_overtime_hours",
        store=True,
        readonly=False,
    )
    move_overtime_hours = fields.Float(
        "Số giờ tăng ca di chuyển",
        compute="compute_move_overtime_hours",
        store=True,
        help="Số giờ tăng ca di chuyển (ngoài ca) của nhân viên với hệ số 1",
    )
    move_overtime_hours_salary = fields.Float(
        "Số giờ tăng ca di chuyển phân bổ lương",
        compute="compute_recog_overtime_hours",
        store=True,
    )
    is_trial_day = fields.Boolean(
        "Ngày làm thử việc", compute="_compute_is_trial_day", store=True, readonly=False
    )
    check_in_time = fields.Char(
        string="Giờ vào", compute="_compute_check_in_time", store=False, readonly=False
    )
    check_out_time = fields.Char(
        string="Giờ ra", compute="_compute_check_out_time", store=False, readonly=False
    )
    area_category_id = fields.Many2one(
        "area.category",
        string="Khu vực",
        related="employee_id.area_category_id",
        store=True,
        readonly=False,
    )
    group_id = fields.Many2one(
        "sv.employee.group",
        related="employee_id.group_id",
        string="Nhóm/ Chi nhánh",
        store=True,
    )
    full_work = fields.Boolean(
        "Làm đủ công",
        help="Tích vào nếu nhân viên làm đủ công trong ngày",
        default=False,
    )
    standard_work = fields.Float(
        string="Công chuẩn",
        compute="_compute_standard_work",
        store=True,
        help="Số công chuẩn theo ca làm việc và ngày trong tuần.",
    )
    compensation_work_normal = fields.Float(
        string="Công ngày thường còn lại",
        compute="_compute_compensation_work_normal",
        digits=(16, 2),
        store=True,
        help="Công chuẩn trừ đi công ngày thường.",
    )
    late_or_early = fields.Boolean(
        string="Đi muộn về sớm",
        compute="compute_late_early",
        store=True,
        readonly=False,
    )
    late = fields.Boolean(
        string="Đi muộn", compute="compute_late_early", store=True, readonly=False
    )
    early = fields.Boolean(
        string="Về sớm", compute="compute_late_early", store=True, readonly=False
    )
    log_ids = fields.One2many(
        "driver.attendance.log", "hr_attendance_id", string="Lịch sử chi tiết"
    )

    has_gps_log = fields.Boolean(
        string="Có chấm công GPS",
        compute="_compute_has_gps_log",
        store=True,
        help="Tích chọn nếu có ít nhất một bản ghi GPS liên kết với lượt chấm công này.",
    )

    @api.depends("log_ids")
    def _compute_has_gps_log(self):
        for record in self:
            record.has_gps_log = bool(record.log_ids)

    @api.depends(
        "check_in",
        "check_out",
        "explanation_ids",
        "explanation_ids.state",
        "explanation_ids.is_missing_check",
    )
    def _compute_is_missing_check(self):
        for rec in self:
            rec.is_missing_check = False
            if rec.check_in and rec.check_out:
                Leave = self.env["hr.leave"]
                leaves = Leave.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", rec.attendance_date),
                        ("request_date_to", ">=", rec.attendance_date),
                    ],
                    limit=1,
                )
                if not leaves:
                    job = rec.employee_id.job_id
                    if job and job.is_regional_director:
                        continue
                    if job and job.is_regional_director_two:
                        rec.is_missing_check = rec.check_in == rec.check_out
                    else:
                        rec.is_missing_check = (
                            rec.check_in == rec.check_out
                            and rec.check_in_time != "00:00:00"
                        )
            approved_expls = rec.explanation_ids.filtered(
                lambda expl: expl.state == "approved"
            )
            if approved_expls:
                rec.is_missing_check = approved_expls[0].is_missing_check

    @api.model
    def recompute_is_missing_check_batch(self, batch_size=1000):
        Attendance = self.env["hr.attendance"].sudo()
        total = Attendance.search_count([])
        offset = 0
        while offset < total:
            records = Attendance.search([], offset=offset, limit=batch_size)
            records._compute_is_missing_check()
            offset += batch_size

        return True

    @api.depends(
        "explanation_ids",
        "explanation_ids.state",
        "explanation_ids.late_or_early",
        "late_minutes",
        "early_leave_minutes",
    )
    def compute_late_early(self):
        for rec in self:
            rec.late_or_early = False
            rec.late = False
            rec.early = False
            child_minutes = 0.0
            if rec.employee_id and rec.attendance_date:
                valid_children = rec.employee_id.children_ids.filtered(lambda c: c.date)
                if valid_children:
                    # Lấy đứa con út (ngày sinh gần nhất)
                    child = valid_children.sorted(lambda c: c.date, reverse=True)[0]
                    child_birth_date = child.date
                    if child_birth_date:
                        end_date = child_birth_date + relativedelta(months=12)
                        # Nếu ngày chấm công nằm trong khoảng 12 tháng từ khi sinh
                        if child_birth_date <= rec.attendance_date <= end_date:
                            child_minutes = 60.0
            total_violation = rec.late_minutes + rec.early_leave_minutes
            # xet truong hop co con nho
            if child_minutes:
                if total_violation > child_minutes:
                    rec.late_or_early = True
                    if rec.late_minutes == 0:
                        rec.early = True
                    elif rec.early_leave_minutes == 0:
                        rec.late = True
                    # Nếu phút đi muộn nhiều hơn phút về sớm -> Tính là early
                    else:
                        if rec.late_minutes > rec.early_leave_minutes:
                            rec.early = True
                            rec.late = False
                        else:
                            rec.late = True
                            rec.early = False
            else:
                if rec.late_minutes > 0:
                    rec.late_or_early = True
                    rec.late = True
                if rec.early_leave_minutes > 0:
                    rec.early = True
                    rec.late_or_early = True

            approved_expls = rec.explanation_ids.filtered(
                lambda expl: expl.state == "approved"
            )
            if approved_expls:
                rec.late_or_early = approved_expls[0].late_or_early
                rec.late = approved_expls[0].late
                rec.early = approved_expls[0].early

    @api.depends("employee_id", "attendance_date", "standard_work")
    def compute_unpaid_day(self):
        Leave = self.env["hr.leave"]
        for rec in self:
            rec.unpaid_day = 0.0
            if rec.employee_id and rec.attendance_date:
                leaves = Leave.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("holiday_status_id.x_leave_type_code", "=", "KL"),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", rec.attendance_date),
                        ("request_date_to", ">=", rec.attendance_date),
                    ]
                )
                rec.unpaid_day = min(
                    sum(leaves.mapped("number_work")), rec.standard_work
                )

    @api.depends("employee_id", "attendance_date", "standard_work")
    def compute_off_day(self):
        Leave = self.env["hr.leave"]
        for rec in self:
            rec.off_day = 0.0
            if rec.employee_id and rec.attendance_date:
                leaves = Leave.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        (
                            "holiday_status_id.x_leave_type_code",
                            "in",
                            ("NC", "NT", "SN", "NCC", "DL"),
                        ),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", rec.attendance_date),
                        ("request_date_to", ">=", rec.attendance_date),
                    ]
                )
                rec.off_day = min(sum(leaves.mapped("number_work")), rec.standard_work)

    @api.depends("employee_id", "attendance_date", "standard_work")
    def compute_leave_day(self):
        Leave = self.env["hr.leave"]
        for rec in self:
            rec.leave_day = 0.0
            rec.leave_hours_used = 0.0
            if rec.employee_id and rec.attendance_date:
                leaves = Leave.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("holiday_status_id.x_leave_type_code", "in", ("P", "NB")),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", rec.attendance_date),
                        ("request_date_to", ">=", rec.attendance_date),
                    ]
                )
                p_leaves = leaves.filtered(
                    lambda l: l.holiday_status_id.x_leave_type_code == "P"
                )
                rec.leave_day = min(
                    sum(p_leaves.mapped("number_work")), 1.0, rec.standard_work
                )
                nb_leaves = leaves.filtered(
                    lambda l: l.holiday_status_id.x_leave_type_code == "NB"
                )
                leave_hours_used = 0
                for leave in nb_leaves:
                    # nếu đơn nghỉ bù dài ngày ví dụ 24h cho 3 ngày thì mỗi ngày 8h
                    leave_hours_used += (
                        leave.leave_hours / leave.number_work
                        if leave.number_work > 1
                        else leave.leave_hours
                    )
                rec.leave_hours_used = leave_hours_used

    @api.depends("employee_id", "attendance_date", "leave_hours_used", "standard_work")
    def compute_leave_work(self):
        Leave = self.env["hr.leave"]
        for rec in self:
            rec.leave_work = 0.0
            if rec.employee_id and rec.attendance_date:
                leaves = Leave.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("holiday_status_id.x_leave_type_code", "=", "NB"),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", rec.attendance_date),
                        ("request_date_to", ">=", rec.attendance_date),
                    ]
                )
                rec.leave_work = min(
                    sum(leaves.mapped("number_work")), rec.standard_work
                )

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

    @api.depends("standard_work", "work_normal")
    def _compute_compensation_work_normal(self):
        for rec in self:
            rec.compensation_work_normal = rec.standard_work - rec.work_normal
            if rec.compensation_work_normal < 0:
                rec.compensation_work_normal = 0.0

    @api.depends("explanation_ids", "explanation_ids.state")
    def _compute_has_explanation(self):
        for rec in self:
            rec.has_explanation = False
            for expl in rec.explanation_ids:
                if expl.state == "approved":
                    rec.has_explanation = True
                    continue

    @api.depends("check_in")
    def _compute_check_in_time(self):
        for rec in self:
            if rec.check_in:
                check_in_vn = rec.check_in + timedelta(hours=7)
                rec.check_in_time = check_in_vn.strftime("%H:%M:%S")
            else:
                rec.check_in_time = ""

    @api.depends("check_out")
    def _compute_check_out_time(self):
        for rec in self:
            if rec.check_out:
                check_out_vn = rec.check_out + timedelta(hours=7)
                rec.check_out_time = check_out_vn.strftime("%H:%M:%S")
            else:
                rec.check_out_time = ""

    @api.depends("sick_day", "maternity_day", "standard_work")
    def compute_sick_maternity_day(self):
        hr_leave_model = self.env["hr.leave"]
        for rec in self:
            rec.sick_day = 0.0
            rec.maternity_day = 0.0
            if rec.employee_id and rec.attendance_date:
                leaves = hr_leave_model.search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("holiday_status_id.x_leave_type_code", "=", "OM"),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", rec.attendance_date),
                        ("request_date_to", ">=", rec.attendance_date),
                    ]
                )
                rec.sick_day = min(sum(leaves.mapped("number_work")), rec.standard_work)
            rec.sick_maternity_day = rec.sick_day + rec.maternity_day

    @api.depends(
        "explanation_ids", "explanation_ids.state", "explanation_ids.explanation_reason"
    )
    def _compute_work_business(self):
        valid_reasons = {"collaborate", "inventory", "opening", "promotion"}
        for att in self:
            count = sum(
                1
                for expl in att.explanation_ids
                if expl.state == "approved" and expl.explanation_reason in valid_reasons
            )
            att.work_business = float(count)

    @api.depends("employee_id", "attendance_date")
    def _compute_is_trial_day(self):
        emp_ids = list(set(self.mapped("employee_id").ids))
        if not emp_ids:
            for rec in self:
                rec.is_trial_day = False
            return
        self.env.cr.execute(
            """
                SELECT v.employee_id, v.contract_date_start, v.contract_date_end,
                       v.trial_date_start, v.trial_date_end,
                       ct.code_contract_type = 'trial' AS is_trial_type
                FROM hr_version v
                LEFT JOIN hr_contract_type ct ON ct.id = v.contract_type_id
                WHERE v.employee_id = ANY(%s)
                  AND v.contract_date_start IS NOT NULL
            """,
            [emp_ids],
        )

        version_data = self.env.cr.dictfetchall()
        version_map = defaultdict(list)
        for row in version_data:
            version_map[row["employee_id"]].append(row)
        for rec in self:
            is_trial = False
            att_date = rec.attendance_date
            if att_date and rec.employee_id:
                versions = version_map.get(rec.employee_id.id, [])
                for v in versions:
                    c_start = v["contract_date_start"]
                    c_end = v["contract_date_end"]

                    if c_start <= att_date and (not c_end or att_date <= c_end):
                        if v["is_trial_type"]:
                            is_trial = True
                            break
                        t_start = v["trial_date_start"]
                        t_end = v["trial_date_end"]
                        if t_start and t_end and t_start <= att_date <= t_end:
                            is_trial = True
                            break

            rec.is_trial_day = is_trial

    @api.depends(
        "explanation_ids.coefficient",
        "explanation_ids.state",
        "explanation_ids.explanation_reason",
        "leave_ids.overtime_type",
        "leave_ids.coefficient",
        "leave_ids.state",
        "employee_id",
        "day_type",
    )
    def compute_coefficient(self):
        for rec in self:
            rec.coefficient = 1.0
            approved_expls = rec.explanation_ids.filtered(
                lambda expl: expl.state == "approved"
            )
            if approved_expls:
                rec.coefficient = approved_expls[0].coefficient
                continue

            if rec.employee_id and rec.day_type == "holiday":
                group = rec.employee_id.group_id
                required_shift = bool(group and group.required_shift)
                is_business = bool(group and group.is_business)
                if required_shift or is_business:
                    Overtime = self.env["overtime.coefficient"]
                    area = rec.employee_id.area_category_id
                    code = area.code if area else ""
                    if code == "KKD":
                        overtime_type = "overtime"
                        coeff = Overtime.search(
                            [
                                ("area_id", "=", area.id),
                                ("overtime_type", "=", overtime_type),
                                ("day_type", "=", rec.day_type),
                            ],
                            limit=1,
                        )
                        rec.coefficient = coeff.coefficient if coeff else 1.0
                        continue

            approved_leaves = rec.leave_ids.filtered(
                lambda leave: (
                    leave.state == "validate"
                    and leave.overtime_type
                    in ("inventory", "opening", "promotion", "overtime")
                    and leave.coefficient
                )
            )
            if approved_leaves:
                rec.coefficient = approved_leaves[0].coefficient

    @api.depends(
        "attendance_date", "actual_resource_calendar_id", "employee_id.area_category_id"
    )
    def compute_day_type(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        CalendarLeave = self.env["resource.calendar.leaves"]
        for rec in self:
            rec.day_type = False
            rec.dayofweek = False
            if not rec.attendance_date:
                continue

            explain_date = rec.attendance_date
            rec.dayofweek = str(explain_date.weekday())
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

            calendar = rec.actual_resource_calendar_id
            if not calendar:
                continue

            weekday = int(rec.dayofweek)
            filter_func = partial(lambda a, wd: int(a.dayofweek) == wd, wd=weekday)
            attendance = calendar.attendance_ids.filtered(filter_func)

            if not attendance:
                rec.day_type = "week_off"
            else:
                rec.day_type = "normal"

    @api.depends(
        "employee_id",
        "standard_work",
        "attendance_date",
        "day_type",
        "work_holiday",
        "explanation_ids",
        "actual_resource_calendar_id",
        "coefficient",
        "explanation_ids.is_holiday",
    )
    def compute_is_holiday(self):
        for rec in self:
            rec.is_holiday = 0
            calendar = rec.actual_resource_calendar_id
            if not rec.attendance_date:
                continue
            explain_date = rec.attendance_date
            if rec.day_type == "holiday":
                rec.is_holiday = min(1, rec.standard_work)
                if (
                    rec.employee_id
                    and rec.employee_id.onboard_time
                    and explain_date < rec.employee_id.onboard_time
                ):
                    rec.is_holiday = 0
                    continue
                if not calendar:
                    continue
                # ưu tiên lấy theo giải trình công
                approved_explanations = rec.explanation_ids.filtered(
                    lambda expl: expl.state == "approved"
                )
                if approved_explanations:
                    rec.is_holiday = (
                        sum(approved_explanations.mapped("is_holiday"))
                        if sum(approved_explanations.mapped("is_holiday")) > 1
                        else 1
                    )
                    continue
                # nv khối kinh doanh k có giải trình công thì lấy theo công thức
                area = rec.employee_id.area_category_id
                number_work = calendar.number_work
                if area.code == "KKD":
                    if rec.work_holiday * number_work >= 1:
                        rec.is_holiday = (
                            rec.coefficient * rec.work_holiday * number_work
                        )
                    else:
                        rec.is_holiday = 1 + rec.work_holiday

    @api.depends(
        "check_in",
        "check_out",
        "actual_resource_calendar_id",
        "work_time_from",
        "work_time_to",
        "day_type",
        "is_missing_check",
        "attendance_date",
        "work_normal",
        "standard_work",
        "leave_ids.state",
    )
    def compute_late_early_minutes(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.actual_overtime_hours = 0.0
            if rec.work_normal == rec.standard_work:
                continue
            if rec.day_type == "holiday" or rec.is_missing_check:
                continue
            if (
                rec.employee_id
                and rec.employee_id.job_id
                and getattr(rec.employee_id.job_id, "is_regional_director", False)
            ):
                continue
            job = rec.employee_id.job_id
            if job and job.is_regional_director_two:
                continue
            if not (
                rec.check_in
                and rec.check_out
                and rec.attendance_date
                and rec.work_time_from is not None
                and rec.work_time_to is not None
            ):
                continue
            try:
                check_in = pytz.utc.localize(rec.check_in).astimezone(tz)
                check_out = pytz.utc.localize(rec.check_out).astimezone(tz)
                start_hour = int(rec.work_time_from)
                start_minute = int((rec.work_time_from - start_hour) * 60)
                end_hour = int(rec.work_time_to)
                end_minute = int((rec.work_time_to - end_hour) * 60)
                standard_start = tz.localize(
                    datetime.combine(
                        rec.attendance_date, time(hour=start_hour, minute=start_minute)
                    )
                )
                standard_end = tz.localize(
                    datetime.combine(
                        rec.attendance_date, time(hour=end_hour, minute=end_minute)
                    )
                )
                flexible_hour = (
                    rec.actual_resource_calendar_id.flexible_attendance or 0.0
                )
                flex_latest_start = standard_start + timedelta(hours=flexible_hour)
                flex_latest_end = standard_end + timedelta(hours=flexible_hour)

                if check_in < standard_start:
                    actual_start = standard_start
                    actual_end = standard_end
                elif check_in <= flex_latest_start:
                    delta = check_in - standard_start
                    actual_start = standard_start + delta
                    actual_end = standard_end + delta
                else:
                    actual_start = flex_latest_start
                    actual_end = flex_latest_end

                actual_overtime_hours = 0
                if check_out > actual_end and rec.day_type == "normal":
                    actual_overtime_hours = check_out - actual_end
                elif rec.day_type != "normal":
                    actual_overtime_hours = min(
                        check_out - check_in, actual_end - actual_start
                    )

                rec.actual_overtime_hours = round(
                    actual_overtime_hours.total_seconds() / 3600.0, 3
                )

            except Exception:
                continue

    def _calculate_late_early_per_ca(
        self, check_in, check_out, actual_start, actual_end, leave_intervals
    ):
        """Tính số phút muộn/sớm cho 1 khung giờ ca làm việc cụ thể."""
        late = 0.0
        early = 0.0
        if not check_in or not check_out or check_in >= check_out:
            return {"late": 0.0, "early": 0.0}
        # Tính muộn
        if actual_start < check_in < actual_end:
            calc_check_in = min(check_in, actual_end)
            late_duration = (calc_check_in - actual_start).total_seconds() / 60.0
            leave_in_late = 0.0
            for l_s, l_e in leave_intervals:
                overlap_s = max(actual_start, l_s)
                overlap_e = min(calc_check_in, l_e)
                if overlap_s < overlap_e:
                    leave_in_late += (overlap_e - overlap_s).total_seconds() / 60.0
            late = max(0, late_duration - leave_in_late)

        # Tính sớm
        if actual_start < check_out < actual_end:
            calc_check_out = max(check_out, actual_start)
            early_duration = (actual_end - calc_check_out).total_seconds() / 60.0
            leave_in_early = 0.0
            for l_s, l_e in leave_intervals:
                overlap_s = max(calc_check_out, l_s)
                overlap_e = min(actual_end, l_e)
                if overlap_s < overlap_e:
                    leave_in_early += (overlap_e - overlap_s).total_seconds() / 60.0
            early = max(0, early_duration - leave_in_early)

        return {"late": late, "early": early}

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
        "check_in",
        "check_out",
        "day_type",
        "actual_resource_calendar_id",
        "dayofweek",
        "explanation_ids",
        "explanation_ids.state",
        "leave_ids",
        "leave_ids.state",
        "explanation_ids.explanation_work",
        "attendance_date",
        "leave_day",
        "off_day",
        "unpaid_day",
        "sick_day",
        "maternity_day",
        "leave_hours_used",
        "standard_work",
    )
    def compute_work_day(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.work_normal = 0.0
            rec.work_week_off = 0.0
            rec.work_holiday = 0.0
            unconverted_ceremony = 0
            rec.late_minutes = 0
            rec.early_leave_minutes = 0
            rec.unconverted_ceremony = unconverted_ceremony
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

            approved_explanations = rec.explanation_ids.filtered(
                lambda expl: expl.state == "approved" and expl.explanation_work
            )
            if approved_explanations:
                rec.late_minutes = rec.explanation_ids[0].late_minutes
                rec.early_leave_minutes = rec.explanation_ids[0].early_leave_minutes
                if rec.day_type == "normal":
                    rec.work_normal = sum(
                        approved_explanations.mapped("explanation_work")
                    )
                elif rec.day_type == "holiday":
                    # nếu gtc vào ngày lễ thì công đi làm ngày lễ chưa quy đổi = công giải trình
                    rec.unconverted_ceremony = approved_explanations[0].explanation_work
                continue
            # nếu ca là OFF thì công = 0
            if (
                rec.actual_resource_calendar_id
                and rec.actual_resource_calendar_id.name
                and rec.actual_resource_calendar_id.name.lower() == "off"
            ):
                continue
            if rec.standard_work in (
                rec.leave_day,
                rec.off_day,
                rec.unpaid_day,
                rec.sick_maternity_day,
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

            if rec.full_work and rec.day_type == "normal":
                rec.work_normal = rec.standard_work
                continue

            job = rec.employee_id.job_id
            if rec.employee_id and job:
                if getattr(job, "is_regional_director", False):
                    if rec.check_in or rec.check_out:
                        if rec.day_type == "normal":
                            rec.work_normal = rec.standard_work
                        continue

                elif (
                    getattr(job, "is_regional_director_two", False)
                    and rec.check_in
                    and rec.check_out
                    and rec.check_in != rec.check_out
                ):
                    if rec.day_type == "normal":
                        rec.work_normal = rec.standard_work
                    continue

            if rec.check_in == rec.check_out:
                continue
            if not (
                rec.check_in
                and rec.check_out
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
            check_in_local = rec.check_in.astimezone(tz)
            check_out_local = rec.check_out.astimezone(tz)
            flexible_hour = getattr(calendar, "flexible_attendance", 0.0) or 0.0
            break_minutes = calendar.break_minutes or 0.0
            total_worked_minutes = 0.0
            total_actual_work_ratio = 0.0
            morning_late_minutes = 0.0
            morning_late = False
            late_1hour = afternoon = False
            attendance_lines.sort(key=lambda l: l.hour_from)
            # Lấy tất cả đơn nghỉ phép hợp lệ trong ngày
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
            is_full_leave_session = False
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
            total_late_min = 0.0
            total_early_min = 0.0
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
                    # 2. Tính số phút nghỉ phép trong khung giờ GỐC này
                    leave_overlap_standard = 0.0
                    for l_start, l_end in leave_intervals:
                        o_start = max(ca_start, l_start)
                        o_end = min(ca_end, l_end)
                        if o_start < o_end:
                            leave_overlap_standard += (
                                o_end - o_start
                            ).total_seconds() / 60.0
                    standard_duration = (ca_end - ca_start).total_seconds() / 60.0
                    # 3. Kiểm tra nếu đã nghỉ phép gần như toàn bộ ca gốc (>= 95% ca) Thì không áp dụng linh hoạt cho ca này nữa
                    is_full_leave_session = (
                        leave_overlap_standard >= standard_duration * 0.95
                    )

                    if idx == 0:
                        if is_full_leave_session:
                            actual_start = ca_start
                            actual_end = min(check_out_local, ca_end)
                            afternoon = True
                        else:
                            flex_start = ca_start + timedelta(hours=flexible_hour)
                            flex_end = ca_end + timedelta(hours=flexible_hour)
                            if check_in_local <= ca_start:
                                actual_start = ca_start
                                actual_end = min(check_out_local, ca_end)
                                calc_flex_start = ca_start
                                calc_flex_end = ca_end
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
                                calc_flex_start = check_in_local
                                calc_flex_end = morning_end
                            else:
                                actual_start = check_in_local
                                actual_end = min(check_out_local, flex_end)
                                morning_late = True
                                late_1hour = True
                                morning_late_minutes = flexible_hour * 60.0
                                calc_flex_start = ca_start + timedelta(
                                    hours=flexible_hour
                                )
                                calc_flex_end = ca_end + timedelta(
                                    minutes=morning_late_minutes
                                )
                                if check_in_local > ca_end:
                                    actual_start = check_in_local
                                    actual_end = ca_end
                                    calc_flex_start = ca_start
                                    calc_flex_end = ca_end
                                    afternoon = True

                            late_early = rec._calculate_late_early_per_ca(
                                check_in_local,
                                check_out_local,
                                calc_flex_start,
                                calc_flex_end,
                                leave_intervals,
                            )
                            total_late_min += late_early["late"]
                            total_early_min += late_early["early"]
                        worked_minutes = rec._subtract_leave_minutes(
                            actual_start, actual_end, leave_intervals
                        )
                        total_worked_minutes += worked_minutes
                    if idx > 0:
                        calc_flex_start = ca_start
                        calc_flex_end = ca_end
                        flex_start = ca_start
                        flex_end = ca_end
                        if morning_late and not late_1hour:
                            check_in_local = ca_start + timedelta(
                                minutes=morning_late_minutes
                            )
                            calc_flex_start = flex_start = ca_start + timedelta(
                                minutes=morning_late_minutes
                            )
                            calc_flex_end = flex_end = ca_end + timedelta(
                                minutes=morning_late_minutes
                            )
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

                        late_early = rec._calculate_late_early_per_ca(
                            check_in_local,
                            check_out_local,
                            calc_flex_start,
                            calc_flex_end,
                            leave_intervals,
                        )
                        total_late_min += late_early["late"]
                        total_early_min += late_early["early"]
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
                late_early = rec._calculate_late_early_per_ca(
                    check_in_local, check_out_local, ca_start, ca_end, leave_intervals
                )
                total_late_min += late_early["late"]
                total_early_min += late_early["early"]
                worked_minutes = rec._subtract_leave_minutes(
                    actual_start, actual_end, leave_intervals
                )
                worked_minutes = max(worked_minutes - break_minutes, 0.0)
                total_worked_minutes += worked_minutes
            if full_day:
                # hệ số tối đa là 1, nếu ca full ngày nhưng nghỉ nửa ngày thì là 0.5
                max_ratio = 0.5 if is_full_leave_session else 1
                total_actual_work_ratio = (
                    min(
                        (total_worked_minutes + child_minutes) / total_required_minutes,
                        max_ratio,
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
                            (total_worked_minutes + child_minutes)
                            / (total_required_minutes / 2),
                            0.5,
                        )
                        if total_required_minutes > 0
                        else 0.0
                    )

            # if afternoon and total_actual_work_ratio > 0.5:
            #     total_actual_work_ratio = 0.5
            if rec.day_type == "normal":
                rec.work_normal = number_work * round(total_actual_work_ratio, 3)
            elif rec.day_type == "week_off":
                rec.work_week_off = round(total_actual_work_ratio, 3)
            elif rec.day_type == "holiday":
                rec.work_holiday = round(total_actual_work_ratio, 3)
                unconverted_ceremony = (
                    round(total_actual_work_ratio, 3) * rec.standard_work
                )
                rec.unconverted_ceremony = unconverted_ceremony

            rec.late_minutes = round(total_late_min)
            rec.early_leave_minutes = round(total_early_min)

    @api.depends(
        "explanation_ids", "explanation_ids.move_time_out_work", "explanation_ids.state"
    )
    def compute_move_overtime_hours(self):
        for rec in self:
            rec.move_overtime_hours = 0.0
            approved_expls = rec.explanation_ids.filtered(
                lambda expl: expl.state == "approved"
            )
            if approved_expls:
                rec.move_overtime_hours = approved_expls[0].move_time_out_work

    @api.depends(
        "explanation_ids",
        "explanation_ids.overtime_hours",
        "explanation_ids.state",
        "day_type",
        "actual_resource_calendar_id",
        "check_in",
        "check_out",
        "leave_ids.hours_of_break",
        "leave_ids.hours_overtime",
        "coefficient",
        "move_overtime_hours",
    )
    def compute_recog_overtime_hours(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            old_val = rec._origin.overtime_leave_hours or 0.0
            rec.recog_overtime_hours = 0.0
            rec.salary_hours = 0
            rec.overtime_leave_hours = 0
            rec.convert_overtime_hours = 0
            rec.move_overtime_hours_salary = rec.move_overtime_hours

            approved_expls = rec.explanation_ids.filtered(
                lambda expl: expl.state == "approved"
            )
            if approved_expls:
                area = rec.employee_id.area_category_id if rec.employee_id else False
                code = area.code if area else ""
                if (
                    approved_expls[0].explanation_reason == "overtime"
                    and code == "KKD"
                    and rec.day_type == "holiday"
                ):
                    continue
                rec.recog_overtime_hours = approved_expls[0].overtime_hours
                rec.convert_overtime_hours = round(
                    rec.coefficient * rec.recog_overtime_hours, 2
                )
                rec.salary_hours = approved_expls[0].salary_hours
                rec.overtime_leave_hours = approved_expls[0].allocated_buffer_hours
                rec.move_overtime_hours_salary = approved_expls[0].move_time_in_salary
                diff = rec.overtime_leave_hours - old_val
                if diff != 0:
                    rec.sudo()._update_leave_allocation(diff)

                continue

            # Tìm tất cả đơn tăng ca được duyệt trong ngày của nhân viên
            leaves = self.env["hr.leave"].search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "=", "validate"),
                    ("type", "=", "overtime"),
                    ("request_date_from", "=", rec.attendance_date),
                ]
            )
            if not leaves:
                diff = 0 - old_val
                if diff != 0:
                    rec.sudo()._update_leave_allocation(diff)
                continue

            dt_in_vn = pytz.utc.localize(rec.check_in).astimezone(tz)
            dt_out_vn = pytz.utc.localize(rec.check_out).astimezone(tz)
            actual_in = dt_in_vn.hour + dt_in_vn.minute / 60.0
            actual_out = dt_out_vn.hour + dt_out_vn.minute / 60.0
            total_recog_hours = 0.0
            leave_allocations = []
            for leave in leaves:
                leave_start = leave.request_hour_from
                leave_end = leave.request_hour_to
                overlap_start = max(actual_in, leave_start)
                overlap_end = min(actual_out, leave_end)
                if overlap_end > overlap_start:
                    actual_duration_hours = overlap_end - overlap_start
                    if (actual_duration_hours * 60.0) < (leave.number_minutes or 0.0):
                        continue
                    max_allowed_from_leave = (
                        leave_end - leave_start
                    ) - leave.hours_of_break
                    actual_after_break = actual_duration_hours - leave.hours_of_break
                    recog_for_this_leave = min(
                        max(0, actual_after_break), max_allowed_from_leave
                    )
                    total_recog_hours += recog_for_this_leave
                    leave_allocations.append(
                        {
                            "hours": recog_for_this_leave,
                            "type": leave.type,
                            "coefficient": leave.coefficient,
                        }
                    )

            real_coefficient = rec.coefficient
            if total_recog_hours > 0:
                temp_salary_hours = 0.0
                # Lấy hạn mức tối đa từ Khu vực (Area Category)
                max_limit = (
                    rec.employee_id.area_category_id.minimum_allocation_hours
                    if rec.employee_id.area_category_id
                    else 0.0
                )
                # Tính tổng salary_hours đã dùng trong tháng này (trước ngày hiện tại)
                first_day = rec.attendance_date.replace(day=1)
                used_salary_hours = sum(
                    self.env["hr.attendance"]
                    .search(
                        [
                            ("employee_id", "=", rec.employee_id.id),
                            ("attendance_date", ">=", first_day),
                            ("attendance_date", "<", rec.attendance_date),
                        ]
                    )
                    .mapped("salary_hours")
                )
                for alloc in leave_allocations:
                    real_coefficient = alloc.get("coefficient", real_coefficient)
                    if alloc["type"] == "salary":
                        temp_salary_hours += alloc["hours_overtime"]
                    elif alloc["type"] == "leave":
                        temp_salary_hours += 0.0
                    elif alloc["type"] == "other":
                        remaining_limit = max(
                            0.0, max_limit - used_salary_hours - temp_salary_hours
                        )
                        can_allocate = min(alloc["hours_overtime"], remaining_limit)
                        temp_salary_hours += can_allocate
                rec.salary_hours = temp_salary_hours
                # = rec.hours_overtime
                rec.recog_overtime_hours = total_recog_hours
                rec.convert_overtime_hours = round(
                    real_coefficient * total_recog_hours, 2
                )
                rec.overtime_leave_hours = max(
                    0.0,
                    rec.convert_overtime_hours
                    + rec.move_overtime_hours
                    - rec.salary_hours,
                )
                diff = rec.overtime_leave_hours - old_val
                if diff != 0:
                    rec.sudo()._update_leave_allocation(diff)

    @api.depends("check_in")
    def _compute_attendance_date(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            if rec.check_in:
                local_dt = rec.check_in.astimezone(tz)
                rec.attendance_date = local_dt.date()
            else:
                rec.attendance_date = False

    @api.constrains("employee_id", "attendance_date")
    def _check_unique_attendance_per_day(self):
        for rec in self:
            if not rec.employee_id or not rec.attendance_date:
                continue

            count = self.search_count(
                [
                    ("id", "!=", rec.id),
                    ("employee_id", "=", rec.employee_id.id),
                    ("attendance_date", "=", rec.attendance_date),
                ]
            )

            if count > 0:
                raise ValidationError(
                    _("Nhân viên %s đã có chấm công trong ngày %s!")
                    % (rec.employee_id.name, rec.attendance_date)
                )

    @api.depends("attendance_date", "actual_resource_calendar_id")
    def compute_work_time_range(self):
        for rec in self:
            rec.work_time_from = 0.0
            rec.work_time_to = 0.0
            calendar = rec.actual_resource_calendar_id
            attendance_date = rec.attendance_date
            if not calendar or not attendance_date:
                continue
            weekday = attendance_date.weekday()
            hour_from_field = f"day_{weekday}_hour_from"
            hour_to_field = f"day_{weekday}_hour_to"
            rec.work_time_from = getattr(calendar, hour_from_field, 0.0)
            rec.work_time_to = getattr(calendar, hour_to_field, 0.0)

    @api.depends(
        "employee_id",
        "attendance_date",
        "explanation_ids",
        "explanation_ids.explained_resource_calendar_id",
        "leave_ids",
        "leave_ids.state",
        "leave_ids.resource_calendar_id",
    )
    def compute_actual_resource_calendar_id(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        employee_ids = self.mapped("employee_id.id")
        months = list(
            set(
                self.mapped(
                    lambda r: (
                        str(r.attendance_date.month) if r.attendance_date else None
                    )
                )
            )
        )
        years = list(
            set(
                self.mapped(
                    lambda r: r.attendance_date.year if r.attendance_date else None
                )
            )
        )
        if None in months:
            months.remove(None)
        if None in years:
            years.remove(None)
        shift_lines = self.env["shift.assignment.line"].search(
            [
                ("employee_id", "in", employee_ids),
                ("month", "in", months),
                ("year", "in", years),
            ]
        )

        line_map = {}
        for line in shift_lines:
            key = (line.employee_id.id, line.month, line.year)
            line_map[key] = line

        for rec in self:
            rec.actual_resource_calendar_id = False
            if rec.explanation_ids:
                approved_explanations = rec.explanation_ids.filtered(
                    lambda expl: (
                        expl.state == "approved" and expl.explained_resource_calendar_id
                    )
                )
                if approved_explanations:
                    rec.actual_resource_calendar_id = approved_explanations[
                        0
                    ].explained_resource_calendar_id
                    continue

            employee = rec.employee_id
            att_date = rec.attendance_date
            if not employee or not att_date:
                continue

            att_date_local = (
                datetime.combine(att_date, datetime.min.time())
                .replace(tzinfo=tz)
                .date()
            )
            day = att_date_local.day
            month = str(att_date_local.month)
            year = att_date_local.year
            shift_line = line_map.get((employee.id, month, year))
            calendar = None
            if shift_line:
                field_name = f"day_{day}"
                if hasattr(shift_line, field_name):
                    calendar = getattr(shift_line, field_name)

            group = employee.group_id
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
            if not calendar or (calendar and calendar.name.strip().lower() == "off"):
                approved_leave = self.env["hr.leave"].search(
                    [
                        ("employee_id", "=", employee.id),
                        ("state", "=", "validate"),
                        ("request_date_from", "<=", att_date),
                        ("request_date_to", ">=", att_date),
                    ],
                    limit=1,
                )
                if approved_leave:
                    calendar = approved_leave[0].resource_calendar_id
            if calendar and calendar.calendar_id:
                rec.actual_resource_calendar_id = calendar.calendar_id
            elif calendar:
                rec.actual_resource_calendar_id = calendar

    @api.constrains("check_in", "check_out", "employee_id")
    def _check_validity(self):
        """Verifies the validity of the attendance record compared to the others from the same employee.
        For the same employee we must have :
        Overriding this method to remove the following constraints:
            * maximum 1 "open" attendance record (without check_out)
        Kee this constraint:
            * no overlapping time slices with previous employee records
        """
        for attendance in self:
            # we take the latest attendance before our check_in time and check it doesn't overlap with ours
            last_attendance_before_check_in = self.env["hr.attendance"].search(
                [
                    ("employee_id", "=", attendance.employee_id.id),
                    ("check_in", "<=", attendance.check_in),
                    ("id", "!=", attendance.id),
                ],
                order="check_in desc",
                limit=1,
            )
            if (
                last_attendance_before_check_in
                and last_attendance_before_check_in.check_out
                and last_attendance_before_check_in.check_out > attendance.check_in
            ):
                raise exceptions.ValidationError(
                    _(
                        "Cannot create new attendance record for %(empl_name)s, the employee was already checked in on %(datetime)s",
                        empl_name=attendance.employee_id.name,
                        datetime=format_datetime(
                            self.env, attendance.check_in, dt_format=False
                        ),
                    )
                )

            if attendance.check_out:
                # we verify that the latest attendance with check_in time before our check_out time
                # is the same as the one before our check_in time computed before, otherwise it overlaps
                last_attendance_before_check_out = self.env["hr.attendance"].search(
                    [
                        ("employee_id", "=", attendance.employee_id.id),
                        ("check_in", "<", attendance.check_out),
                        ("id", "!=", attendance.id),
                    ],
                    order="check_in desc",
                    limit=1,
                )
                if (
                    last_attendance_before_check_out
                    and last_attendance_before_check_in
                    != last_attendance_before_check_out
                ):
                    raise exceptions.ValidationError(
                        _(
                            "Cannot create new attendance record for %(empl_name)s, the employee was already checked in on %(datetime)s",
                            empl_name=attendance.employee_id.name,
                            datetime=format_datetime(
                                self.env,
                                last_attendance_before_check_out.check_in,
                                dt_format=False,
                            ),
                        )
                    )

    def convert_time_to_float(self, time_obj):
        if not time_obj:
            return 0.0

        datetime_in_user_tz = format_time(self.env, time_obj, time_format="HH:mm")
        hour = int(datetime_in_user_tz.split(":")[0])
        minute = int(datetime_in_user_tz.split(":")[1])
        return float_round(hour + minute / 60, precision_digits=3)

    @api.depends("check_in", "check_out", "employee_id", "hr_change_shift_id.shift_id")
    def _compute_time_compare(self):
        for record in self:
            record.update(
                {
                    "checkin_check": False,
                    "checkout_check": False,
                    "checkin_ref": False,
                    "checkout_ref": False,
                    "checkout_morning_ref": False,
                    "checkin_afternoon_ref": False,
                    "worked_hours_cal": 0,
                    "overtime_cal": 0,
                }
            )

            if not record.check_in or (
                not record.employee_id and not record.hr_change_shift_id
            ):
                continue

            # resource_calendar = record.hr_change_shift_id.shift_id if record.hr_change_shift_id \
            #     else record.employee_id.resource_calendar_id
            resource_calendar = False
            resource_calendar = (
                record.hr_change_shift_id.shift_id
                if record.hr_change_shift_id
                else record.employee_id.resource_calendar_id
                if record.employee_id
                else False
            )

            if not resource_calendar:
                continue

            weekday = str(record.check_in.weekday())
            attendances = resource_calendar.attendance_ids.filtered(
                lambda a, wd=weekday: a.dayofweek == wd and a.day_period != "lunch"
            )

            morning_att = attendances.filtered(lambda a: a.day_period == "morning")
            afternoon_att = attendances.filtered(lambda a: a.day_period == "afternoon")

            if morning_att:
                checkin_time = record.check_in.time() if record.check_in else None
                record.checkin_check = (
                    (
                        record.convert_time_to_float(checkin_time)
                        - morning_att[0].hour_from
                    )
                    if checkin_time
                    else None
                )
                if len(morning_att) >= 2:
                    record.checkin_ref = min(
                        morning_att[0].hour_from, morning_att[1].hour_from
                    )
                    record.checkout_morning_ref = max(
                        morning_att[0].hour_to, morning_att[1].hour_to
                    )
                else:
                    record.checkin_ref = morning_att[0].hour_from
                    record.checkout_morning_ref = morning_att[0].hour_to

            if afternoon_att:
                checkout_time = record.check_out.time() if record.check_out else None
                record.checkout_check = (
                    (
                        record.convert_time_to_float(checkout_time)
                        - afternoon_att[0].hour_to
                    )
                    if checkout_time
                    else None
                )

                if len(afternoon_att) >= 2:
                    record.checkout_ref = max(
                        afternoon_att[0].hour_to, afternoon_att[1].hour_to
                    )
                    record.checkin_afternoon_ref = min(
                        afternoon_att[0].hour_from, afternoon_att[1].hour_from
                    )
                else:
                    record.checkout_ref = afternoon_att[0].hour_to
                    record.checkin_afternoon_ref = afternoon_att[0].hour_from
            if record.check_in and record.check_out:
                if (
                    self.convert_time_to_float(record.check_in.time())
                    > record.checkout_morning_ref
                ):
                    record.worked_hours_cal = (
                        self.convert_time_to_float(record.check_out.time())
                        - record.checkin_afternoon_ref
                    )
                elif (
                    self.convert_time_to_float(record.check_in.time())
                    < record.checkout_morning_ref
                ):
                    break_time = float(
                        self.env["ir.config_parameter"]
                        .sudo()
                        .get_param("sv_payroll.break_time")
                        or "1.0"
                    )
                    record.worked_hours_cal = (
                        self.convert_time_to_float(record.check_out.time())
                        - record.checkin_ref
                        - break_time
                    )

                record.overtime_cal = (
                    record.convert_time_to_float(record.check_out.time())
                    - record.checkout_ref
                )

    @api.depends("check_in")
    def _compute_day_of_week(self):
        for record in self:
            if record.check_in:
                weekday = (record.check_in.weekday()) % 7
                record.dayofweek = str(weekday)
            else:
                record.dayofweek = False

    @api.depends("employee_id", "check_in")
    def _compute_overtime(self):
        for record in self:
            if record.check_in and record.employee_id:
                approve_req = self.env["hr.overtime.request"].search(
                    [
                        ("employee_id", "=", record.employee_id.id),
                        ("date_from", "<=", record.check_in),
                        ("date_to", ">=", record.check_in),
                        ("state", "=", "approve"),
                    ]
                )
                if approve_req:
                    record.is_overtime_approved = True
                else:
                    record.is_overtime_approved = False
            else:
                record.is_overtime_approved = False

    @api.model
    def cron_create_full_attendance(self):
        """Tự động tạo attendance full công cho các job đánh dấu full công"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        today = fields.Date.context_today(self)

        local_dt = tz.localize(datetime.combine(today, time.min))
        utc_dt = local_dt.astimezone(pytz.UTC).replace(tzinfo=None)

        jobs = self.env["hr.job"].search([("is_full_work", "=", True)])
        if not jobs:
            return

        employees = self.env["hr.employee"].search(
            [("job_id", "in", jobs.ids), ("work_status", "=", "working")]
        )
        if not employees:
            return
        existing_att = self.search(
            [("employee_id", "in", employees.ids), ("attendance_date", "=", today)]
        )
        attended_ids = set(existing_att.mapped("employee_id").ids)
        target_emps = employees.filtered(lambda e: e.id not in attended_ids)
        if not target_emps:
            return

        vals_list = []
        for emp in target_emps:
            vals_list.append(
                {
                    "employee_id": emp.id,
                    "attendance_date": today,
                    "check_in": utc_dt,
                    "check_out": utc_dt,
                    "full_work": True,
                }
            )
        if vals_list:
            self.create(vals_list)

    def backfill_full_attendance(self, start_date=date(2026, 1, 1), end_date=None):
        """
        Tạo attendance full công cho các job đánh dấu full công
        từ start_date đến end_date (mặc định: hôm nay).
        """
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        if not end_date:
            end_date = fields.Date.context_today(self)
        jobs = self.env["hr.job"].search([("is_full_work", "=", True)])
        if not jobs:
            return

        employees = self.env["hr.employee"].search([("id", "=", 3256)])
        # employees = self.env['hr.employee'].search([('job_id', 'in', jobs.ids)])
        if not employees:
            return

        existing_att = self.search(
            [
                ("employee_id", "in", employees.ids),
                ("attendance_date", ">=", start_date),
                ("attendance_date", "<=", end_date),
            ]
        )
        existing = {(att.employee_id.id, att.attendance_date) for att in existing_att}

        vals_list = []
        current_date = start_date
        while current_date <= end_date:
            local_dt = tz.localize(datetime.combine(current_date, time.min))
            utc_dt = local_dt.astimezone(pytz.UTC).replace(tzinfo=None)
            for emp in employees:
                if emp.id not in employees.ids:
                    continue
                if (emp.id, current_date) in existing:
                    continue
                vals_list.append(
                    {
                        "employee_id": emp.id,
                        "attendance_date": current_date,
                        "check_in": utc_dt,
                        "check_out": utc_dt,
                        "full_work": True,
                    }
                )
            current_date += timedelta(days=1)
        if vals_list:
            self.create(vals_list)

    def _action_recompute_fields(self):
        self._compute_attendance_date()
        self.compute_coefficient()
        self._compute_work_business()
        self.compute_sick_maternity_day()
        self.compute_off_day()
        self.compute_unpaid_day()
        self.compute_is_holiday()
        self.compute_leave_work()
        self.compute_leave_day()
        self._compute_is_missing_check()
        self.compute_late_early_minutes()
        self.compute_late_early()
        self.compute_move_overtime_hours()
        self.compute_recog_overtime_hours()

    @api.model
    def get_attendance_in_month(
        self,
        **kwargs,
    ):
        """Trả về dữ liệu chấm công cho từng ngày trong tháng
        1: xanh dương, 2: cam, 3: đỏ, 4: xám, 5: trắng, 6: trắng, 7: tím
        """
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        month = kwargs.get("month")
        year = kwargs.get("year")
        if not employee or not month or not year:
            return {}
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        contract = self.env["hr.version"].search(
            [
                ("employee_id", "=", employee.id),
                ("contract_date_start", "<=", last_day),
                "|",
                ("contract_date_end", ">=", first_day),
                ("contract_date_end", "=", False),
            ],
            limit=1,
            order="contract_date_start desc",
        )
        today = fields.Date.today()
        attendances = self.sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("attendance_date", ">=", first_day),
                ("attendance_date", "<=", last_day),
            ]
        )

        data = {}
        total_work = 0.0
        day = first_day
        explanations = (
            self.env["hr.attendance.explanation"]
            .sudo()
            .search(
                [
                    ("employee_id", "=", employee.id),
                    ("explanation_date", ">=", first_day),
                    ("explanation_date", "<=", last_day),
                    ("state", "not in", ["draft", "cancel"]),
                ]
            )
        )

        while day <= last_day:
            att_today = attendances.filtered(lambda a: a.attendance_date == day)
            check_in = att_today[0].check_in if att_today else ""
            check_out = att_today[0].check_out if att_today else ""
            if check_in:
                check_in = check_in.replace(tzinfo=pytz.UTC).astimezone(tz)
            if check_out:
                check_out = check_out.replace(tzinfo=pytz.UTC).astimezone(tz)

            work_normal = att_today.work_normal if att_today else 0.0
            is_holiday = att_today.is_holiday if att_today else 0.0
            leave_day = att_today.leave_day if att_today else 0.0
            leave_work = att_today.leave_work if att_today else 0.0
            off_day = att_today.off_day if att_today else 0.0
            night_shift = (
                1
                if att_today.actual_resource_calendar_id
                and att_today.actual_resource_calendar_id.name == "CD"
                else 0.0
            )
            day_work_sum = (
                work_normal
                + is_holiday
                + leave_day
                + leave_work
                + off_day
                + night_shift
            )
            total_work += day_work_sum

            late_minutes = att_today.late_minutes if att_today else 0
            early_leave_minutes = att_today.early_leave_minutes if att_today else 0
            work_normal = att_today.work_normal if att_today else 0.0
            actual_resource_calendar_id = (
                att_today.actual_resource_calendar_id if att_today else False
            )
            actual_resource_calendar_name = (
                actual_resource_calendar_id.name if actual_resource_calendar_id else ""
            )
            actual_resource_calendar_display_name = (
                actual_resource_calendar_id.display_name
                if actual_resource_calendar_id
                else ""
            )

            state = "3"
            # 6. chưa onboard
            if employee.onboard_time and employee.onboard_time > day:
                state = "6"
            # 5. chưa đến
            elif today < day:
                state = "5"
            else:
                # 4. off day
                is_off = False
                group = employee.group_id
                required_shift = bool(group and group.required_shift)
                is_business = bool(group and group.is_business)
                if required_shift or is_business:
                    sheet = (
                        self.env["shift.assignment.sheet"]
                        .sudo()
                        .search(
                            [
                                ("month", "=", str(month)),
                                ("year", "=", year),
                                ("line_ids.employee_id", "=", employee.id),
                            ],
                            limit=1,
                        )
                    )
                    if sheet:
                        line = sheet.line_ids.filtered(
                            lambda l: l.employee_id.id == employee.id
                        )
                        if line:
                            day_field = (
                                f"day_{day.day}"
                                if isinstance(day, (datetime, date))
                                else f"day_{day}"
                            )
                            shift = getattr(line, day_field, False)
                            if (
                                shift
                                and shift.name
                                and shift.name.strip().lower() == "off"
                            ):
                                is_off = True
                else:
                    calendar_id = contract.resource_calendar_id
                    if calendar_id:
                        weekday = str(day.weekday())
                        attn = calendar_id.attendance_ids.filtered(
                            lambda a: a.dayofweek == weekday
                        )
                        if not attn:
                            is_off = True
                if is_off:
                    state = "4"
                else:
                    # 2. nghỉ có hưởng lương
                    if not att_today:
                        state = "3"
                    if att_today and att_today.standard_work > 0:
                        # neu la ngay nghi le
                        if (
                            att_today.is_holiday
                            + att_today.leave_day
                            + att_today.off_day
                        ) >= att_today.standard_work:
                            state = "2"
                        else:
                            if (
                                att_today.work_normal >= att_today.standard_work
                                or (
                                    att_today.work_normal
                                    + att_today.leave_day
                                    + att_today.leave_work
                                )
                                >= att_today.standard_work
                            ):
                                state = "1"
                            else:
                                state = "3"

            # có giải trình công thì màu tím
            if explanations.filtered(
                lambda e: e.explanation_date == day and e.state != "refused"
            ):
                state = "7"

            data[day.strftime("%Y-%m-%d")] = {
                "state": state,
                "check_in": check_in.strftime("%Y-%m-%d %H:%M:%S") if check_in else "",
                "check_out": check_out.strftime("%Y-%m-%d %H:%M:%S")
                if check_out
                else "",
                "late_minutes": late_minutes,
                "early_leave_minutes": early_leave_minutes,
                "work_normal": float(work_normal),
                "actual_resource_calendar_id": actual_resource_calendar_id.id
                if actual_resource_calendar_id
                else "",
                "actual_resource_calendar_name": actual_resource_calendar_name,
                "actual_resource_calendar_display_name": actual_resource_calendar_display_name,
            }

            day += timedelta(days=1)
        return data

    @api.model
    def get_attendance_for_one_employee(
        self,
        **kwargs,
    ):
        """Trả về dữ liệu chấm công cho từng ngày trong tháng"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        employee_id = kwargs.get("id")
        month = kwargs.get("month")
        year = kwargs.get("year")
        employee = self.env["hr.employee"].browse(employee_id)
        if not employee or not month or not year:
            return {}
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        contract = self.env["hr.version"].search(
            [
                ("employee_id", "=", employee.id),
                ("contract_date_start", "<=", last_day),
                "|",
                ("contract_date_end", ">=", first_day),
                ("contract_date_end", "=", False),
            ],
            limit=1,
            order="contract_date_start desc",
        )

        today = fields.Date.today()
        attendances = self.sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("attendance_date", ">=", first_day),
                ("attendance_date", "<=", last_day),
            ]
        )
        data = {}
        total_work = 0.0
        day = first_day
        while day <= last_day:
            att_today = attendances.filtered(lambda a: a.attendance_date == day)
            check_in = att_today[0].check_in if att_today else ""
            check_out = att_today[0].check_out if att_today else ""
            if check_in:
                check_in = check_in.replace(tzinfo=pytz.UTC).astimezone(tz)
            if check_out:
                check_out = check_out.replace(tzinfo=pytz.UTC).astimezone(tz)

            work_normal = att_today.work_normal if att_today else 0.0
            is_holiday = att_today.is_holiday if att_today else 0.0
            leave_day = att_today.leave_day if att_today else 0.0
            leave_work = att_today.leave_work if att_today else 0.0
            off_day = att_today.off_day if att_today else 0.0
            night_shift = (
                1
                if att_today.actual_resource_calendar_id
                and att_today.actual_resource_calendar_id.name == "CD"
                else 0.0
            )
            day_work_sum = (
                work_normal
                + is_holiday
                + leave_day
                + leave_work
                + off_day
                + night_shift
            )
            total_work += day_work_sum

            late_minutes = att_today.late_minutes if att_today else 0
            early_leave_minutes = att_today.early_leave_minutes if att_today else 0
            work_normal = att_today.work_normal if att_today else 0.0
            actual_resource_calendar_id = (
                att_today.actual_resource_calendar_id if att_today else False
            )
            actual_resource_calendar_name = (
                actual_resource_calendar_id.name if actual_resource_calendar_id else ""
            )
            actual_resource_calendar_display_name = (
                actual_resource_calendar_id.display_name
                if actual_resource_calendar_id
                else ""
            )

            state = "3"
            # 6. chưa onboard
            if employee.onboard_time and employee.onboard_time > day:
                state = "6"
            # 5. chưa đến
            elif today < day:
                state = "5"
            else:
                # 4. off day
                is_off = False
                group = employee.group_id
                required_shift = bool(group and group.required_shift)
                is_business = bool(group and group.is_business)
                if required_shift or is_business:
                    sheet = (
                        self.env["shift.assignment.sheet"]
                        .sudo()
                        .search(
                            [
                                ("month", "=", str(month)),
                                ("year", "=", year),
                                ("line_ids.employee_id", "=", employee.id),
                            ],
                            limit=1,
                        )
                    )
                    if sheet:
                        line = sheet.line_ids.filtered(
                            lambda l: l.employee_id.id == employee.id
                        )
                        if line:
                            day_field = (
                                f"day_{day.day}"
                                if isinstance(day, (datetime, date))
                                else f"day_{day}"
                            )
                            shift = getattr(line, day_field, False)
                            if (
                                shift
                                and shift.name
                                and shift.name.strip().lower() == "off"
                            ):
                                is_off = True
                else:
                    calendar_id = contract.resource_calendar_id
                    if calendar_id:
                        weekday = str(day.weekday())
                        attn = calendar_id.attendance_ids.filtered(
                            lambda a: a.dayofweek == weekday
                        )
                        if not attn:
                            is_off = True
                if is_off:
                    state = "4"
                else:
                    # 2. nghỉ có hưởng lương
                    if not att_today:
                        state = "3"
                    else:
                        # neu la ngay nghi le
                        if (
                            att_today.is_holiday
                            + att_today.leave_day
                            + att_today.off_day
                        ) >= 1:
                            state = "2"
                        else:
                            if (
                                att_today.work_normal >= att_today.standard_work
                                or (
                                    att_today.work_normal
                                    + att_today.leave_day
                                    + att_today.leave_work
                                )
                                >= att_today.standard_work
                            ):
                                state = "1"
                            else:
                                state = "3"

            if att_today.explanation_ids:
                state = "7"  # có giải trình công thì màu tím

            data[day.strftime("%Y-%m-%d")] = {
                "state": state,
                "check_in": check_in.strftime("%Y-%m-%d %H:%M:%S") if check_in else "",
                "check_out": check_out.strftime("%Y-%m-%d %H:%M:%S")
                if check_out
                else "",
                "late_minutes": late_minutes,
                "early_leave_minutes": early_leave_minutes,
                "work_normal": float(work_normal),
                "actual_resource_calendar_id": actual_resource_calendar_id.id
                if actual_resource_calendar_id
                else "",
                "actual_resource_calendar_name": actual_resource_calendar_name,
                "actual_resource_calendar_display_name": actual_resource_calendar_display_name,
            }

            day += timedelta(days=1)
        return data

    @api.model
    def get_total_work_in_month(
        self,
        **kwargs,
    ):
        """Trả về dữ liệu chấm công cho từng ngày trong tháng"""
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        month = kwargs.get("month")
        year = kwargs.get("year")
        if not employee or not month or not year:
            return {}
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        contract = self.env["hr.version"].search(
            [
                ("employee_id", "=", employee.id),
                ("contract_date_start", "<=", last_day),
                "|",
                ("contract_date_end", ">=", first_day),
                ("contract_date_end", "=", False),
            ],
            limit=1,
            order="contract_date_start desc",
        )
        standard_work = 0.0
        if contract:
            standard_work_map = (
                self.env["hr.version"]
                .sudo()
                .count_standard_work(contract.ids, month=month, year=year)
            )
            standard_work = standard_work_map.get(contract.id, 0.0)
        attendances = self.sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("attendance_date", ">=", first_day),
                ("attendance_date", "<=", last_day),
            ]
        )

        total_work = 0.0
        day = first_day
        count_missing_check = 0
        count_late = count_early = 0
        total_recog_overtime_hours = total_salary_hours = total_overtime_leave_hours = 0
        while day <= last_day:
            att_today = attendances.filtered(lambda a: a.attendance_date == day)
            count_missing_check += 1 if att_today and att_today.is_missing_check else 0
            count_late += 1 if att_today and att_today.late else 0
            count_early += 1 if att_today and att_today.early else 0
            work_normal = att_today.work_normal if att_today else 0.0
            is_holiday = att_today.is_holiday if att_today else 0.0
            leave_day = att_today.leave_day if att_today else 0.0
            leave_work = att_today.leave_work if att_today else 0.0
            off_day = att_today.off_day if att_today else 0.0
            night_shift = (
                1
                if att_today.actual_resource_calendar_id
                and att_today.actual_resource_calendar_id.name == "CD"
                else 0.0
            )
            day_work_sum = (
                work_normal
                + is_holiday
                + leave_day
                + leave_work
                + off_day
                + night_shift
            )
            total_work += day_work_sum
            total_recog_overtime_hours += att_today.recog_overtime_hours
            total_salary_hours += att_today.salary_hours
            total_overtime_leave_hours += att_today.overtime_leave_hours
            day += timedelta(days=1)
        return {
            "total_work": round(total_work, 2),
            "standard_work": round(standard_work, 2),
            "count_missing_check": count_missing_check,
            "count_late": count_late,
            "count_early": count_early,
            "recog_overtime_hours": round(total_recog_overtime_hours, 2),
            "salary_hours": round(total_salary_hours, 2),
            "overtime_leave_hours": round(total_overtime_leave_hours, 2),
        }

    @api.model
    def get_employee_total_work_in_month(
        self,
        **kwargs,
    ):
        """Trả về dữ liệu chấm công cho từng ngày trong tháng"""
        employee_id = kwargs.get("id")
        month = kwargs.get("month")
        year = kwargs.get("year")
        employee = self.env["hr.employee"].browse(employee_id)
        if not employee or not month or not year:
            return {}
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        contract = self.env["hr.version"].search(
            [
                ("employee_id", "=", employee.id),
                ("contract_date_start", "<=", last_day),
                "|",
                ("contract_date_end", ">=", first_day),
                ("contract_date_end", "=", False),
            ],
            limit=1,
            order="contract_date_start desc",
        )
        standard_work = 0.0
        if contract:
            standard_work_map = (
                self.env["hr.version"]
                .sudo()
                .count_standard_work(contract.ids, month=month, year=year)
            )
            standard_work = standard_work_map.get(contract.id, 0.0)
        attendances = self.sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("attendance_date", ">=", first_day),
                ("attendance_date", "<=", last_day),
            ]
        )

        total_work = 0.0
        total_recog_overtime_hours = 0.0
        total_salary_hours = 0.0
        total_overtime_leave_hours = 0.0
        day = first_day
        count_missing_check = 0
        count_late = count_early = 0
        while day <= last_day:
            att_today = attendances.filtered(lambda a: a.attendance_date == day)
            count_missing_check += 1 if att_today and att_today.is_missing_check else 0
            count_late += 1 if att_today and att_today.late else 0
            count_early += 1 if att_today and att_today.early else 0
            work_normal = att_today.work_normal if att_today else 0.0
            is_holiday = att_today.is_holiday if att_today else 0.0
            leave_day = att_today.leave_day if att_today else 0.0
            leave_work = att_today.leave_work if att_today else 0.0
            off_day = att_today.off_day if att_today else 0.0
            night_shift = (
                1
                if att_today.actual_resource_calendar_id
                and att_today.actual_resource_calendar_id.name == "CD"
                else 0.0
            )
            day_work_sum = (
                work_normal
                + is_holiday
                + leave_day
                + leave_work
                + off_day
                + night_shift
            )
            total_work += day_work_sum
            total_recog_overtime_hours += att_today.recog_overtime_hours
            total_salary_hours += att_today.salary_hours
            total_overtime_leave_hours += att_today.overtime_leave_hours
            day += timedelta(days=1)
        return {
            "total_work": round(total_work, 2),
            "standard_work": round(standard_work, 2),
            "count_missing_check": count_missing_check,
            "count_late": count_late,
            "count_early": count_early,
            "recog_overtime_hours": round(total_recog_overtime_hours, 2),
            "salary_hours": round(total_salary_hours, 2),
            "overtime_leave_hours": round(total_overtime_leave_hours, 2),
        }

    @api.model
    def get_attendance_today(self):
        """Trả về dữ liệu chấm công của ngày hôm nay"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )

        if not employee:
            return {}

        today = fields.Date.today()
        # Tìm bản ghi chấm công của ngày hôm nay
        att_today = self.sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("attendance_date", "=", today),
            ],
            limit=1,
        )
        check_in = att_today.check_in if att_today else ""
        check_out = att_today.check_out if att_today else ""
        # Chuyển sang giờ Việt Nam nếu có dữ liệu
        if check_in:
            if check_in.tzinfo is None:
                check_in = pytz.utc.localize(check_in)
            check_in = check_in.astimezone(tz)

        if check_out:
            if check_out.tzinfo is None:
                check_out = pytz.utc.localize(check_out)
            check_out = check_out.astimezone(tz)
        # Lấy các thông tin khác
        late_minutes = att_today.late_minutes if att_today else 0
        early_leave_minutes = att_today.early_leave_minutes if att_today else 0
        work_normal = att_today.work_normal if att_today else 0.0
        actual_resource_calendar_id = (
            att_today.actual_resource_calendar_id if att_today else False
        )
        actual_resource_calendar_name = (
            actual_resource_calendar_id.name if actual_resource_calendar_id else ""
        )
        actual_resource_calendar_display_name = (
            actual_resource_calendar_id.display_name
            if actual_resource_calendar_id
            else ""
        )
        return {
            "attendance_date": today.strftime("%Y-%m-%d"),
            "check_in": check_in.strftime("%Y-%m-%d %H:%M:%S") if check_in else "",
            "check_out": check_out.strftime("%Y-%m-%d %H:%M:%S") if check_out else "",
            "late_minutes": late_minutes,
            "early_leave_minutes": early_leave_minutes,
            "work_normal": float(work_normal),
            "actual_resource_calendar_id": actual_resource_calendar_id.id
            if actual_resource_calendar_id
            else "",
            "actual_resource_calendar_name": actual_resource_calendar_name,
            "actual_resource_calendar_display_name": actual_resource_calendar_display_name,
            "is_missing_check": att_today.is_missing_check
            if att_today.is_missing_check
            else False,
            "late_or_early": att_today.late_or_early
            if att_today.late_or_early
            else False,
            "late": att_today.late if att_today.late else False,
            "early": att_today.early if att_today.early else False,
        }

    @api.model
    def fix_seconds_attendance_from_date(self):
        """
        Làm tròn giây check_in / check_out theo batch để tránh timeout.
        """
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        utc = pytz.UTC

        from_date = fields.Date.to_date("2025-10-01")
        to_date = fields.Date.to_date("2025-11-30")

        domain = [
            ("attendance_date", ">=", from_date),
            ("attendance_date", "<=", to_date),
            ("check_in", "!=", False),
            ("check_out", "!=", False),
        ]

        batch_size = 500
        processed = 0

        offset = 0
        while True:
            att_records = self.search(domain, limit=batch_size, offset=offset)
            if not att_records:
                break

            for att in att_records:
                # Convert UTC -> VN
                check_in_local = utc.localize(att.check_in).astimezone(tz)
                check_out_local = utc.localize(att.check_out).astimezone(tz)

                # Làm tròn giây
                check_in_local = check_in_local.replace(second=0, microsecond=0)
                check_out_local = check_out_local.replace(second=0, microsecond=0)

                # Convert VN -> UTC (naive)
                new_ci = check_in_local.astimezone(utc).replace(tzinfo=None)
                new_co = check_out_local.astimezone(utc).replace(tzinfo=None)

                if att.check_in != new_ci or att.check_out != new_co:
                    att.write(
                        {
                            "check_in": new_ci,
                            "check_out": new_co,
                        }
                    )

            processed += len(att_records)
            offset += batch_size

            # Commit batch để tránh TIMEOUT và ROLLBACK toàn bộ
            self.env.cr.commit()

        return True

    def _get_hours_per_day(self):
        """Lấy số giờ làm việc tiêu chuẩn từ hợp đồng có hiệu lực tại ngày chấm công"""
        self.ensure_one()
        contract = self.env["hr.version"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("contract_date_start", "<=", self.attendance_date),
                "|",
                ("contract_date_end", ">=", self.attendance_date),
                ("contract_date_end", "=", False),
            ],
            limit=1,
            order="contract_date_start desc",
        )
        calendar = contract.resource_calendar_id if contract else None
        return calendar.hours_per_day if calendar and calendar.hours_per_day else 8.25

    def _update_leave_allocation(self, diff_hours):
        """Hàm tách rời để xử lý tăng/giảm quỹ nghỉ bù"""
        self.ensure_one()
        if diff_hours == 0:
            return
        holiday_status = self.env["hr.leave.type"].search(
            [("x_leave_type_code", "=", "NB")], limit=1
        )
        if not holiday_status:
            return
        hours_per_day = self._get_hours_per_day()
        diff_days = diff_hours / hours_per_day
        allocation = (
            self.env["hr.leave.allocation"]
            .sudo()
            .search(
                [
                    ("employee_id", "=", self.employee_id.id),
                    ("holiday_status_id", "=", holiday_status.id),
                    ("state", "=", "validate"),
                ],
                limit=1,
            )
        )
        if allocation:
            new_total_days = 0
            new_total_days = (
                allocation.number_of_days
                if allocation.number_of_days + diff_days < 0
                else allocation.number_of_days + diff_days
            )
            if new_total_days == 0:
                allocation.sudo().action_refuse()
                # allocation.sudo().unlink()
            else:
                allocation.sudo().write({"number_of_days": new_total_days})
        elif diff_days > 0:
            new_alloc = (
                self.env["hr.leave.allocation"]
                .sudo()
                .create(
                    {
                        "employee_id": self.employee_id.id,
                        "holiday_status_id": holiday_status.id,
                        "number_of_days": diff_days,
                        "name": f"Nghỉ bù từ chấm công ngày {self.attendance_date}",
                        "allocation_type": "regular",
                        "date_from": self.attendance_date,
                    }
                )
            )
            new_alloc.sudo().action_approve()

    def write(self, vals):
        old_hours = {rec.id: max(0, rec.overtime_leave_hours) for rec in self}
        # Thực hiện ghi dữ liệu
        res = super().write(vals)
        # Nếu có thay đổi số giờ nghỉ bù
        if "overtime_leave_hours" in vals:
            for rec in self:
                diff = rec.overtime_leave_hours - old_hours.get(rec.id, 0.0)
                rec._update_leave_allocation(diff)
        return res

    def action_reconcile_nb_allocation_by_today_contract(self):
        """
        Truy thu quỹ NB từ 03/12/2025:
        - SQL: Tính tổng overtime_leave_hours.
        - Python: Lấy hours_per_day từ hợp đồng có hiệu lực vào ngày hôm nay.
        """
        cr = self.env.cr
        today = fields.Date.today()
        holiday_status = (
            self.env["hr.leave.type"]
            .sudo()
            .search([("x_leave_type_code", "=", "NB")], limit=1)
        )
        if not holiday_status:
            return False
        query = """
            SELECT
                employee_id,
                SUM(COALESCE(overtime_leave_hours, 0)) as total_ot_hours
            FROM hr_attendance
            WHERE attendance_date >= '2025-12-03'
              AND overtime_leave_hours > 0
            GROUP BY employee_id
        """
        cr.execute(query)
        results = cr.dictfetchall()
        if not results:
            return True
        for row in results:
            emp_id = row["employee_id"]
            total_hours = row["total_ot_hours"]
            contract = self.env["hr.version"].search(
                [
                    ("employee_id", "=", emp_id),
                    ("contract_date_start", "<=", today),
                    "|",
                    ("contract_date_end", ">=", today),
                    ("contract_date_end", "=", False),
                ],
                limit=1,
                order="contract_date_start desc",
            )

            calendar = contract.resource_calendar_id if contract else None
            hours_per_day = (
                calendar.hours_per_day if calendar and calendar.hours_per_day else 8.25
            )
            diff_days = total_hours / hours_per_day
            allocation = (
                self.env["hr.leave.allocation"]
                .sudo()
                .search(
                    [
                        ("employee_id", "=", emp_id),
                        ("holiday_status_id", "=", holiday_status.id),
                        ("state", "=", "validate"),
                    ],
                    order="id desc",
                    limit=1,
                )
            )
            if allocation:
                allocation.write(
                    {"number_of_days": allocation.number_of_days + diff_days}
                )
            else:
                allocation = (
                    self.env["hr.leave.allocation"]
                    .sudo()
                    .create(
                        {
                            "name": "Nghỉ bù từ chấm công",
                            "employee_id": emp_id,
                            "holiday_status_id": holiday_status.id,
                            "number_of_days": diff_days,
                            "allocation_type": "regular",
                            "state": "confirm",
                            "date_from": "2025-12-03",
                        }
                    )
                )
                allocation.sudo().action_approve()
        return True

    @api.model
    def get_attendance_violation_report(self, **kwargs):
        """
        API Thống kê vi phạm dựa trên các trường boolean có sẵn
        Input: month (int), year (int), department_ids (list), group_ids (list), employee_ids (list)
        """
        month = int(kwargs.get("month"))
        year = int(kwargs.get("year"))
        department_ids = kwargs.get("department_ids", [])
        group_ids = kwargs.get("group_ids", [])
        employee_ids = kwargs.get("employee_ids", [])
        job_ids = kwargs.get("job_ids", [])
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        if not month or not year:
            return {"message": "Thiếu tham số month hoặc year"}
        user = self.env.user
        group_xml_ids = [
            "base.group_system",
            "sv_security.sv_branch_manager",
            "sv_security.sv_manager",
            "sv_security.sv_c_and_b",
            "sv_security.sv_c_and_b_manager",
            "sv_security.sv_division_manager",
            "sv_security.sv_hr_manager",
            "sv_security.sv_director",
        ]
        has_access = any(user.has_group(xml_id) for xml_id in group_xml_ids)
        if not has_access:
            return {"message": "Không có quyền truy cập báo cáo này"}

        emp_domain = [("active", "=", True)]
        if employee_ids:
            emp_domain.append(("id", "in", employee_ids))
        if department_ids:
            emp_domain.append(("department_id", "in", department_ids))
        if group_ids:
            emp_domain.append(("group_id", "in", group_ids))
        if job_ids:
            emp_domain.append(("job_id", "in", job_ids))

        employees = self.env["hr.employee"].search(
            emp_domain, offset=offset, limit=limit
        )
        if not employees:
            return {"message": "Không tìm thấy nhân viên nào phù hợp với tiêu chí lọc"}
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        attendance_records = self.search(
            [
                ("employee_id", "in", employees.ids),
                ("attendance_date", ">=", first_day),
                ("attendance_date", "<=", last_day),
                "|",
                "|",
                ("late", "=", True),
                ("early", "=", True),
                ("is_missing_check", "=", True),
            ]
        )
        report_data = []
        for emp in employees:
            emp_violations = attendance_records.filtered_domain(
                [("employee_id", "=", emp.id)]
            )
            if not emp_violations:
                continue
            # Đếm số lần vi phạm dựa trên các trường boolean
            count_late = len(emp_violations.filtered(lambda r: r.late))
            count_early = len(emp_violations.filtered(lambda r: r.early))
            count_missing = len(emp_violations.filtered(lambda r: r.is_missing_check))
            total_violations = count_late + count_early + count_missing
            report_data.append(
                {
                    "employee_id": emp.id,
                    "employee_code": emp.employee_code or "",
                    "employee_name": emp.name,
                    "department": emp.department_id.name or "",
                    "group": emp.group_id.name or "",
                    "total_late": count_late,
                    "total_early": count_early,
                    "total_missing": count_missing,
                    "total_violations": total_violations,
                }
            )
        return sorted(report_data, key=lambda k: k["total_violations"], reverse=True)

    @api.model
    def get_attendance_violation_details(self, **kwargs):
        """
        API Chi tiết vi phạm chấm công của một nhân viên trong tháng
        Input: month (int), year (int), employee_id (int)
        Output: Danh sách các ngày bị lỗi và chi tiết giờ check-in/out
        """
        month = int(kwargs.get("month"))
        year = int(kwargs.get("year"))
        employee_id = kwargs.get("employee_id")
        if not month or not year or not employee_id:
            return {"message": "Thiếu tham số month, year hoặc employee_id"}
        # 1. Xác định khoảng thời gian của tháng
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        records = self.search(
            [
                ("employee_id", "=", employee_id),
                ("attendance_date", ">=", first_day),
                ("attendance_date", "<=", last_day),
                "|",
                "|",
                ("late", "=", True),
                ("early", "=", True),
                ("is_missing_check", "=", True),
            ],
            order="attendance_date asc",
        )
        if not records:
            return []
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        details = []
        for rec in records:
            check_in_str = ""
            if rec.check_in:
                check_in_str = (
                    rec.check_in.replace(tzinfo=pytz.UTC)
                    .astimezone(tz)
                    .strftime("%H:%M:%S")
                )
            check_out_str = ""
            if rec.check_out:
                check_out_str = (
                    rec.check_out.replace(tzinfo=pytz.UTC)
                    .astimezone(tz)
                    .strftime("%H:%M:%S")
                )
            details.append(
                {
                    "attendance_date": rec.attendance_date.strftime("%d/%m/%Y"),
                    "check_in": check_in_str,
                    "check_out": check_out_str,
                    "late": rec.late,
                    "early": rec.early,
                    "is_missing_check": rec.is_missing_check,
                }
            )
        return details

    @api.model
    def get_top_violations(self, **kwargs):
        month = int(kwargs.get("month"))
        year = int(kwargs.get("year"))
        report_type = kwargs.get("type")  # 'department', 'group', 'employee'
        if not month or not year or not report_type:
            return {"message": "Thiếu tham số month, year hoặc type"}
        user = self.env.user
        has_access = any(
            [
                user.has_group("base.group_system"),
                user.has_group("sv_security.sv_director"),
                user.has_group("sv_security.sv_manager"),
                user.has_group("sv_security.sv_branch_manager"),
                user.has_group("sv_security.sv_hr_manager"),
                user.has_group("sv_security.sv_c_and_b_manager"),
            ]
        )
        if not has_access:
            return {"message": "Bạn không có quyền truy cập dữ liệu này"}
        first_day = date(year, month, 1)
        last_day = date(year, month, calendar_lib.monthrange(year, month)[1])
        if report_type == "employee":
            target_id = "emp.id"
            target_name = "emp.name"
            join_clause = ""
        elif report_type == "department":
            target_id = "dep.id"
            target_name = "COALESCE(dep.name->>'vi_VN', 'Phòng ban không tên')"
            # Dùng INNER JOIN để chỉ lấy nhân viên có phòng ban
            join_clause = "INNER JOIN hr_department dep ON emp.department_id = dep.id"
        elif report_type == "group":
            target_id = "grp.id"
            target_name = "COALESCE(grp.name, 'Nhóm không tên')"
            # Dùng INNER JOIN để chỉ lấy nhân viên có nhóm/chi nhánh
            join_clause = "INNER JOIN sv_employee_group grp ON emp.group_id = grp.id"
        else:
            return {"message": "Type không hợp lệ"}

        query = f"""
                SELECT
                    {target_id} as id,
                    {target_name} as name,
                    SUM(CASE WHEN att.late = True THEN 1 ELSE 0 END) as count_late,
                    SUM(CASE WHEN att.early = True THEN 1 ELSE 0 END) as count_early,
                    SUM(CASE WHEN att.is_missing_check = True THEN 1 ELSE 0 END) as count_missing,
                    (SUM(CASE WHEN att.late = True THEN 1 ELSE 0 END) +
                     SUM(CASE WHEN att.early = True THEN 1 ELSE 0 END) +
                     SUM(CASE WHEN att.is_missing_check = True THEN 1 ELSE 0 END)) as total_violations
                FROM hr_attendance att
                JOIN hr_employee emp ON att.employee_id = emp.id
                {join_clause}
                WHERE att.attendance_date >= %s
                  AND att.attendance_date <= %s
                  AND (att.late = True OR att.early = True OR att.is_missing_check = True)
                GROUP BY {target_id}, {target_name}
                ORDER BY total_violations DESC
                LIMIT 5
            """

        self.env.cr.execute(query, (first_day, last_day))
        return self.env.cr.dictfetchall()
