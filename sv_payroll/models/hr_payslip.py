from odoo import fields, models, api
from datetime import timedelta, datetime, time

from odoo.tools.safe_eval import pytz


class HrPayslip(models.Model):
    _inherit = "hr.payslip"

    attendance_rate_ids = fields.One2many(
        "attendance.rate", "payslip_id", string="Attendance Rate"
    )
    sum_block = fields.Float(
        "Sum Block", compute="_compute_sum_attendance_rate", store=True
    )
    sum_workday = fields.Float(
        "Sum Workday", compute="_compute_sum_attendance_rate", store=True
    )
    sum_regular_working = fields.Float(
        "Sum Regular Working", compute="_compute_sum_attendance_rate", store=True
    )
    sum_rest_day_overtime = fields.Float(
        "Sum Rest Day Overtime", compute="_compute_sum_attendance_rate", store=True
    )
    sum_holiday_overtime = fields.Float(
        "Sum Holiday Overtime", compute="_compute_sum_attendance_rate", store=True
    )
    sum_attendance_points = fields.Float(
        "Sum Attendance Points", compute="_compute_sum_attendance_rate", store=True
    )
    sum_meal_allowance = fields.Float(
        "Sum Meal Allowance", compute="_compute_sum_attendance_rate", store=True
    )
    sum_unpaid_leave = fields.Float(
        "Sum Unpaid Leave", compute="_compute_sum_attendance_rate", store=True
    )
    sum_paid_leave = fields.Float(
        "Sum Paid Leave", compute="_compute_sum_attendance_rate", store=True
    )
    diligence_bonus = fields.Monetary(
        "Diligence Bonus", compute="_compute_diligence_bonus", store=True
    )
    sum_salary_line = fields.Float(
        "Sum Salary Line", compute="_compute_salary_reward_line", store=True
    )
    sum_reward_line = fields.Float(
        "Sum Reward Line", compute="_compute_salary_reward_line", store=True
    )
    sum_overtime_min = fields.Float(
        "Overtime Mins", compute="_compute_overtime", store=True
    )

    dev_sales = fields.Float(string="Development Sales", readonly=True)
    retained_sales = fields.Float(string="Retained Sales", readonly=True)
    cod_opened = fields.Float(string="COD Opened", readonly=True)
    exclusive_product_score = fields.Float(
        string="Exclusive Product Score", readonly=True
    )
    successful_sales = fields.Float(string="Successful Sales", readonly=True)
    new_customer_sales = fields.Float(string="New Customer Sales", readonly=True)
    dev_sales_target = fields.Float(string="Development Sales (Target)", readonly=True)
    retained_sales_target = fields.Float(
        string="Retained Sales (Target)", readonly=True
    )
    cod_opened_target = fields.Float(string="COD Opened (Target)", readonly=True)
    exclusive_product_score_target = fields.Float(
        string="Exclusive Product Score (Target)", readonly=True
    )
    successful_sales_target = fields.Float(
        string="Successful Sales (Target)", readonly=True
    )
    new_customer_sales_target = fields.Float(
        string="New Customer Sales (Target)", readonly=True
    )

    @api.depends("employee_id", "date_from", "date_to")
    def _compute_salary_reward_line(self):
        for record in self:
            record.sum_salary_line = 0
            record.sum_reward_line = 0

            if not record.employee_id:
                continue

            result = self.env["warehouse.salary.calculation"].read_group(
                domain=[
                    ("employee_id", "=", record.employee_id.id),
                    ("month", ">=", record.date_from),
                    ("month", "<=", record.date_to),
                ],
                fields=["salary_line:sum", "bonus_line:sum"],
                groupby=[],
            )
            if result:
                record.sum_salary_line = result[0].get("salary_line", 0)
                record.sum_reward_line = result[0].get("bonus_line", 0)

    @api.depends("sum_attendance_points")
    def _compute_diligence_bonus(self):
        point_configs = self.env["hr.reward.attendance.point.config"].search([])

        bonus_ranges = [
            (config.start_point, config.end_point, config.bonus_amount)
            for config in point_configs
        ]

        for record in self:
            record.diligence_bonus = next(
                (
                    bonus
                    for min_point, max_point, bonus in bonus_ranges
                    if min_point < record.sum_attendance_points <= max_point
                ),
                0,
            )

    @api.depends("attendance_rate_ids")
    def _compute_sum_attendance_rate(self):
        for rec in self:
            rec.sum_block = sum(rec.attendance_rate_ids.mapped("block_late")) + sum(
                rec.attendance_rate_ids.mapped("block_early")
            )
            rec.sum_regular_working = sum(
                rec.attendance_rate_ids.mapped("regular_working")
            )
            rec.sum_rest_day_overtime = sum(
                rec.attendance_rate_ids.mapped("rest_day_overtime")
            )
            rec.sum_holiday_overtime = sum(
                rec.attendance_rate_ids.mapped("holiday_overtime")
            )
            rec.sum_attendance_points = sum(
                rec.attendance_rate_ids.mapped("attendance_points")
            )
            rec.sum_meal_allowance = sum(
                rec.attendance_rate_ids.mapped("meal_allowance")
            )
            rec.sum_unpaid_leave = sum(
                rec.attendance_rate_ids.mapped("day_off_without_pay")
            )
            rec.sum_paid_leave = sum(rec.attendance_rate_ids.mapped("day_off_with_pay"))
            rec.sum_workday = len(
                rec.attendance_rate_ids.filtered(
                    lambda r: r.working_schedule == "work" and not r.public_holiday
                )
            )

    @staticmethod
    def convert_time_to_float(time_obj):
        """Convert time object to float with added 7 hours offset"""
        if not time_obj:
            return 0.0
        return float(time_obj.hour + time_obj.minute / 60 + time_obj.second / 3600) + 7

    def _get_work_entries_in_period(self):
        return self.env["hr.work.entry"].search(
            [
                (
                    "date_start_compute",
                    ">=",
                    datetime.combine(self.date_from, time.min),
                ),
                ("date_stop_compute", "<=", datetime.combine(self.date_to, time.max)),
                ("employee_id", "=", self.employee_id.id),
            ]
        )

    def _get_attendances_in_period(self):
        return self.env["hr.attendance"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("check_in", ">=", self.date_from),
                ("check_in", "<=", self.date_to),
            ]
        )

    def get_date_work_entries(self, date):
        """Get work entries for a specific date"""
        result = {
            "checkin": None,
            "checkout": None,
            "duration_leave_paid": None,
            "leave_paid": None,
            "leave_unpaid": None,
            "work_entry_ids": [],
        }

        work_entries = self._get_work_entries_in_period()

        for work_entry in work_entries:
            if (
                work_entry.date_start.date() == date
                or work_entry.date_stop.date() == date
            ):
                # Add the work entry ID to the list
                result["work_entry_ids"].append(work_entry)

                if (
                    result["checkin"] is None
                    or result["checkin"] > work_entry.date_start
                ):
                    result["checkin"] = work_entry.date_start

                if (
                    result["checkout"] is None
                    or result["checkout"] < work_entry.date_stop
                ):
                    result["checkout"] = work_entry.date_stop

                if work_entry.work_entry_type_id.code == "LEAVE120":
                    result["duration_leave_paid"] = (
                        work_entry.work_entry_type_id.round_days
                    )
                    result["leave_paid"] = work_entry.leave_id.request_unit_half
                elif work_entry.work_entry_type_id.code == "LEAVE90":
                    result["leave_unpaid"] = True

        return result

    def get_resource_data(self, weekofday):
        """Get resource calendar data for a specific weekday"""
        weekofday_str = str(int(weekofday))
        resource_calendar_id = self.employee_id.resource_calendar_id

        resource_calendar_attendances = resource_calendar_id.attendance_ids.filtered(
            lambda a: a.dayofweek == weekofday_str and a.day_period != "lunch"
        )

        morning_attendances = resource_calendar_attendances.filtered(
            lambda a: a.day_period == "morning"
        )
        morning_start = (
            morning_attendances[0].hour_from if morning_attendances else None
        )
        morning_end = morning_attendances[0].hour_to if morning_attendances else None

        afternoon_attendances = resource_calendar_attendances.filtered(
            lambda a: a.day_period == "afternoon"
        )
        afternoon_start = (
            afternoon_attendances[0].hour_from if afternoon_attendances else None
        )
        afternoon_end = (
            afternoon_attendances[0].hour_to if afternoon_attendances else None
        )

        return {
            "morning_start": morning_start,
            "morning_end": morning_end,
            "afternoon_start": afternoon_start,
            "afternoon_end": afternoon_end,
        }

    def get_hr_attendance_data(self, date):
        """Get attendance data for a specific date"""
        result = {
            "att_checkin": None,
            "att_checkout": None,
            "block_late": None,
            "block_early": None,
            "minutes_late_early": None,
            "worked_hours_sun_sat": None,
            "worked_hours_ot_daily": None,
        }

        attendance_recs = self._get_attendances_in_period()

        for hr_attendance in attendance_recs:
            attendance_checkin = (
                hr_attendance.check_in.date() if hr_attendance.check_in else None
            )
            attendance_checkout = (
                hr_attendance.check_out.date() if hr_attendance.check_out else None
            )
            if date in (attendance_checkin, attendance_checkout):
                if (
                    result["att_checkin"] is None
                    or result["att_checkin"] > hr_attendance.check_in
                ):
                    result["att_checkin"] = hr_attendance.check_in

                if (
                    result["att_checkout"] is None
                    or result["att_checkout"] < hr_attendance.check_out
                ):
                    result["att_checkout"] = hr_attendance.check_out

                result["block_late"] = (
                    hr_attendance.block_late_value
                    if hr_attendance.block_late_value >= 0
                    else None
                )
                result["block_early"] = (
                    hr_attendance.block_early_value
                    if hr_attendance.block_early_value >= 0
                    else None
                )
                result["minutes_late_early"] = (
                    hr_attendance.minutes_late_early
                    if hr_attendance.minutes_late_early
                    else None
                )
                result["worked_hours_sun_sat"] = (
                    hr_attendance.worked_hours_cal
                    if hr_attendance.worked_hours_cal > 0 and date.weekday() in (5, 6)
                    else None
                )
                if self.employee_id.department_id.contract_template == "stock":
                    result["worked_hours_ot_daily"] = (
                        hr_attendance.overtime_cal
                        if hr_attendance.worked_hours_cal > 0
                        else 0
                    )

        return result

    def get_late_early_status(self, current_date):
        attendance_data = self.get_hr_attendance_data(current_date)

        block_late = max(attendance_data.get("block_late") or 0, 0)
        block_early = max(attendance_data.get("block_early") or 0, 0)

        # Check status conditions
        if block_late > 0 and block_early > 0:
            return "late_early"
        if block_late > 0:
            return "late"
        if block_early > 0:
            return "early"
        return False

    def get_unpaid_leave(self, date, weekofday, mark_saturday_off=None):
        """Calculate unpaid leave for a specific date"""
        for rec in self.get_date_work_entries(date)["work_entry_ids"]:
            if rec.work_entry_type_id.code == self.get_type_qcc().code:
                return 0
        if mark_saturday_off:
            return 0

        if self.get_date_work_entries(date)["duration_leave_paid"]:
            return 0

        if self.get_date_work_entries(date)["leave_unpaid"]:
            return 1
        if (
            self.get_date_work_entries(date)["checkin"] is None
            and self.get_date_work_entries(date)["checkout"] is None
            and date.weekday() <= 5
        ):
            return 1
        work_entries_in_out = (
            self.get_date_work_entries(date)["checkin"]
            and self.get_date_work_entries(date)["checkout"]
        )
        if (
            not work_entries_in_out
            and date.weekday() <= 5
            and not self.get_day_off_holiday(date)
        ):
            return 1

        attendance_data = self.get_hr_attendance_data(date)
        if attendance_data.get("att_checkin") and attendance_data.get("att_checkout"):
            resource_data = self.get_resource_data(weekofday)

            checkin_time = self.convert_time_to_float(
                attendance_data.get("att_checkin")
            )
            checkout_time = self.convert_time_to_float(
                attendance_data.get("att_checkout")
            )

            late_by_hours = checkin_time - resource_data["morning_start"] > 2

            early_by_hours = resource_data["afternoon_end"] - checkout_time > 2

            if late_by_hours and early_by_hours:
                return 1
            if late_by_hours or early_by_hours:
                return 0.5

        return 0

    def get_paid_leave(self, current_date):
        """Calculate paid leave for a specific date"""
        work_entry_paid = self.get_date_work_entries(current_date)["leave_paid"]

        if work_entry_paid is None:
            return None
        if work_entry_paid:
            return 0.5
        return 1

    def get_meal_allowance(self, current_date):
        """Calculate meal allowance for a specific date"""
        for rec in self.get_date_work_entries(current_date)["work_entry_ids"]:
            if rec.work_entry_type_id.code == self.get_type_qcc().code:
                return 1

        if self.get_date_work_entries(current_date)["duration_leave_paid"]:
            return 0

        attendance_data = self.get_hr_attendance_data(current_date)
        if not attendance_data.get("att_checkin") or not attendance_data.get(
            "att_checkout"
        ):
            return 0

        resource_data = self.get_resource_data(current_date.weekday())
        checkin_time = self.convert_time_to_float(attendance_data["att_checkin"])
        checkout_time = self.convert_time_to_float(attendance_data["att_checkout"])

        if current_date.weekday() == 6:
            if attendance_data.get("att_checkin") and attendance_data.get(
                "att_checkout"
            ):
                return 1
            return 0

        if checkin_time > resource_data.get(
            "morning_end", 0
        ) or checkout_time < resource_data.get("afternoon_start", 0):
            return 0

        return 1

    def get_regular_working(self, current_date):
        """Calculate regular working days for a specific date"""
        if self.get_rest_day_overtime(current_date):
            return 0
        for rec in self.get_date_work_entries(current_date)["work_entry_ids"]:
            if rec.work_entry_type_id.code == self.get_type_qcc().code:
                return 1
        if self.get_date_work_entries(current_date)["duration_leave_paid"]:
            return 1
        if self.get_day_off_holiday(current_date):
            return 0

        if current_date.weekday() == 6:
            return 0

        if (
            self.get_unpaid_leave(current_date, current_date.weekday()) == 0.5
            or self.get_paid_leave(current_date) == 0.5
        ) and current_date.weekday() <= 5:
            return 0.5

        if (
            self.get_unpaid_leave(current_date, current_date.weekday()) == 1
            or self.get_paid_leave(current_date) == 1
        ) and current_date.weekday() <= 5:
            return 0

        attendance_data = self.get_hr_attendance_data(current_date)
        if not attendance_data.get("att_checkin") or not attendance_data.get(
            "att_checkout"
        ):
            return 0

        return 1

    def get_attendance_points(self, current_date, mark_saturday_off=None):
        qcc_point = float(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sv_payroll.forgot_clockin")
        )
        block_point = float(
            self.env["ir.config_parameter"].sudo().get_param("sv_payroll.block_count")
        )
        half_point = float(
            self.env["ir.config_parameter"].sudo().get_param("sv_payroll.half_day_off")
        )
        full_point = float(
            self.env["ir.config_parameter"].sudo().get_param("sv_payroll.full_day_off")
        )

        result = 0

        for rec in self.get_date_work_entries(current_date)["work_entry_ids"]:
            if rec.work_entry_type_id.code == self.get_type_qcc().code:
                result += qcc_point

        if self.get_late_early_status(current_date) == "late":
            result += block_point

        if self.get_late_early_status(current_date) == "early":
            result += block_point
        if self.get_late_early_status(current_date) == "late_early":
            result += block_point * 2

        if (
            self.get_unpaid_leave(current_date, current_date.weekday()) == 0.5
            or self.get_paid_leave(current_date) == 0.5
        ):
            result += half_point

        if (
            self.get_unpaid_leave(current_date, current_date.weekday()) == 1
            or self.get_paid_leave(current_date) == 1
        ) and not mark_saturday_off:
            result += full_point

        return result

    def get_rest_day_overtime(self, current_date):
        """Calculate rest day overtime for a specific date"""
        attendance_data = self.get_hr_attendance_data(current_date)
        if (
            current_date.weekday() == 6
            and attendance_data["att_checkin"]
            and attendance_data["att_checkout"]
        ):
            return 1
        return 0

    def get_holiday_overtime(self, current_date):
        """Calculate holiday overtime for a specific date"""
        if self.get_date_work_entries(current_date)["duration_leave_paid"]:
            return 0

        holiday_dates = self.env["resource.calendar.leaves"].search(
            [
                ("date_from", ">=", self.date_from),
                ("date_to", "<=", self.date_to),
                ("resource_id", "=", None),
            ]
        )

        is_holiday = any(
            holiday.date_from.date() <= current_date <= holiday.date_to.date()
            for holiday in holiday_dates
        )

        attendance_data = self.get_hr_attendance_data(current_date)
        if (
            is_holiday
            and attendance_data["att_checkin"]
            and attendance_data["att_checkout"]
        ):
            return 1

        return 0

    def get_day_off_holiday(self, current_date):

        holiday_dates = self.env["resource.calendar.leaves"].search(
            [
                ("date_from", ">=", self.date_from),
                ("date_to", "<=", self.date_to),
                ("resource_id", "=", None),
            ]
        )

        return any(
            holiday.date_from.date() <= current_date <= holiday.date_to.date()
            for holiday in holiday_dates
        )

    def get_type_qcc(self):
        return self.env.ref("sv_payroll.work_entry_type_qcc")

    def datetime_to_float(self, date_time):
        if not date_time:
            return 0.0

        user_tz = self.env.user.tz or "Asia/Ho_Chi_Minh"
        local_tz = pytz.timezone(user_tz)
        local_dt = date_time.replace(tzinfo=pytz.UTC).astimezone(local_tz)

        hours = local_dt.hour
        minutes = local_dt.minute

        return hours + minutes / 60

    def attendance_rate_compute(self):
        """Compute attendance rates for the payslip period"""
        self.ensure_one()

        attendance_rate = self.env["attendance.rate"]
        attendance_rate.search([("payslip_id", "=", self.id)]).unlink()

        num_day_off_calendar = self.employee_id.resource_calendar_id.dayoff_time
        day_off_of_week = int(self.employee_id.resource_calendar_id.dayof_week)
        date_range = (self.date_to - self.date_from).days + 1

        attendance_records = []
        saturdays = []

        for day in range(date_range):
            current_date = self.date_from + timedelta(days=day)
            is_saturday = current_date.weekday() == day_off_of_week

            # Get work entries and attendance data
            work_entries = self.get_date_work_entries(current_date)
            attendance_data = self.get_hr_attendance_data(current_date)

            mark_saturday_off = False
            if (
                is_saturday
                and not attendance_data.get("att_checkin")
                and not work_entries["checkin"]
            ):
                if num_day_off_calendar > 0:
                    num_day_off_calendar -= 1
                    mark_saturday_off = True
                else:
                    mark_saturday_off = False

            if is_saturday:
                saturdays.append(current_date)

            attendance_rec_data = {
                "payslip_id": self.id,
                "date": current_date,
                "week_of_day": current_date.strftime("%A"),
                "working_schedule": "work" if current_date.weekday() < 6 else "off",
                "public_holiday": self.get_day_off_holiday(current_date),
                "checkin_work_entry": work_entries["checkin"],
                "checkout_work_entry": work_entries["checkout"],
                "checkin_attendance": attendance_data.get("att_checkin"),
                "checkout_attendance": attendance_data.get("att_checkout"),
                "checkin_work_entry_time": self.datetime_to_float(
                    work_entries["checkin"]
                ),
                "checkout_work_entry_time": self.datetime_to_float(
                    work_entries["checkout"]
                ),
                "checkin_attendance_time": self.datetime_to_float(
                    attendance_data.get("att_checkin")
                ),
                "checkout_attendance_time": self.datetime_to_float(
                    attendance_data.get("att_checkout")
                ),
                "work_entry_ids": [
                    (6, 0, [we.id for we in work_entries["work_entry_ids"]])
                ],
                "qcc": any(
                    we.work_entry_type_id.code == self.get_type_qcc().code
                    for we in work_entries["work_entry_ids"]
                ),
                "late_early": self.get_late_early_status(current_date),
                "block_late": attendance_data.get("block_late") or 0,
                "block_early": attendance_data.get("block_early") or 0,
                "minutes_late_early": attendance_data.get("minutes_late_early") or 0,
                "worked_hours_ot_sat_sun": attendance_data.get("worked_hours_sun_sat")
                or 0,
                "worked_hours_ot_daily": attendance_data.get("worked_hours_ot_daily"),
                "day_off_without_pay": self.get_unpaid_leave(
                    current_date, current_date.weekday(), mark_saturday_off
                ),
                "day_off_with_pay": self.get_paid_leave(current_date),
                "meal_allowance": self.get_meal_allowance(current_date),
                "attendance_points": self.get_attendance_points(
                    current_date, mark_saturday_off
                ),
                "regular_working": self.get_regular_working(current_date),
                "rest_day_overtime": self.get_rest_day_overtime(current_date),
                "holiday_overtime": self.get_holiday_overtime(current_date),
            }
            attendance_records.append(attendance_rec_data)

        attendance_rate.create(attendance_records)

        if num_day_off_calendar > 0:
            saturday_records = attendance_rate.search(
                [("payslip_id", "=", self.id), ("date", "in", saturdays)]
            )
            for record in saturday_records[-num_day_off_calendar:]:
                record.write(
                    {
                        "regular_working": 0,
                        "rest_day_overtime": 1,
                    }
                )

        return True

    def action_detail_attendance_rate(self):
        """Open the attendance rate view for the payslip"""
        return {
            "name": "Attendance Rate",
            "type": "ir.actions.act_window",
            "res_model": "attendance.rate",
            "view_mode": "tree,form",
            "views": [
                (self.env.ref("sv_payroll.attendance_rate_view_tree").id, "list"),
                (False, "form"),
            ],
            "domain": [("payslip_id", "=", self.id)],
            "context": {"create": False, "edit": False, "delete": False},
        }

    @api.depends("employee_id", "date_from", "date_to")
    def _compute_overtime(self):
        for record in self:
            record.sum_overtime_min = 0

            if not record.employee_id:
                continue

            result = self.env["hr.attendance"].read_group(
                domain=[
                    ("employee_id", "=", record.employee_id.id),
                    ("check_in", ">=", record.date_from),
                    ("check_in", "<=", record.date_to),
                    ("is_overtime_approved", "=", True),
                ],
                fields=["overtime_cal:sum"],
                groupby=[],
            )
            if result:
                record.sum_overtime_min = result[0].get("overtime_cal", 0)

    @api.model
    def get_list_payslip(self, **kwargs):
        """
                API mobile gọi để lấy danh sách phiếu lương của bản thân
                """
        user_id = self._uid
        offset = kwargs.get('offset', 0)
        limit = kwargs.get('limit', 50)
        date_from = kwargs.get('date_from')
        date_to = kwargs.get('date_to')
        employee = self.env['hr.employee'].search([('user_id', '=', user_id)], limit=1)
        if not employee:
            return {"total": 0, "offset": offset, "limit": limit, "records": []}
        domain = [('employee_id', '=', employee.id), ('state', '=', 'done')]
        if date_from:
            domain.append(('date_from', '>=', date_from))
        if date_to:
            domain.append(('date_to', '<=', date_to))
        payslips = self.sudo().search(domain, offset=offset, limit=limit, order="date_from desc")
        total_count = self.sudo().search_count(domain)
        result = []
        for slip in payslips:
            result.append({
                "id": slip.id,
                "name": slip.name or '',
                "employee_id": slip.employee_id.id,
                "employee_name": slip.employee_id.name,
                "employee_code": slip.employee_id.employee_code or '',
                "date_from": slip.date_from,
                "date_to": slip.date_to,
            })
        data = {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result
        }
        return data

    @api.model
    def get_salary_payslip_details(self, **kwargs):
        """
        API mobile gọi để lấy chi tiết một phiếu lương cụ thể
        """
        payslip_id = kwargs.get('id', 0)
        if not payslip_id:
            raise ValidationError('Thiếu ID phiếu lương.')
        payslip = self.sudo().browse(payslip_id)
        if not payslip.exists():
            raise UserError(f"Không tìm thấy phiếu lương với ID: {payslip_id}.")
        result = [{
            "id": payslip.id,
            "name": payslip.name if payslip.name else '',
            "number": payslip.number if payslip.number else '',
            "date_from": payslip.date_from,
            "date_to": payslip.date_to,
            "employee_id": payslip.employee_id.id,
            "employee_name": payslip.employee_id.name,
            "employee_code": payslip.employee_id.employee_code,
            "job_name": payslip.employee_id.job_id.name if payslip.employee_id.job_id else '',
            'social_insurance_amount': payslip.contract_id.social_insurance_amount if payslip.contract_id else 0,
            'total_salary': payslip.total_salary,
            "work_conversion": payslip.work_conversion,
            "lcd": payslip._get_salary_line_total('LCD'),
            "kpi": payslip._get_salary_line_total('KPI1'),
            'TPC': payslip._get_salary_line_total('TPC'),
            "diligence_kpi": payslip.diligence_kpi,
            "truylinh": payslip.kpi_salary_adjustment if payslip.kpi_salary_adjustment > 0 else 0,
            "real_total_salary": payslip.real_total_salary,
            "truythu": abs(payslip.kpi_salary_adjustment) if payslip.kpi_salary_adjustment < 0 else 0,
            "bhxh": payslip._get_salary_line_total('TBHXHCN'),
            "tncn": payslip._get_salary_line_total('TNCN'),
            "doanphi": payslip._get_salary_line_total('ĐP'),
            "total_minus": payslip.total_minus,
            "total_received": payslip._get_salary_line_total('CK'),
        }]
        data = {
            "records": result
        }
        return data
