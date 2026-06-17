from odoo import models, api
from datetime import datetime, timedelta
import pytz


class ResourceCalendarLeave(models.Model):
    _inherit = "resource.calendar.leaves"

    @api.model
    def cron_create_attendance_holiday(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        today = datetime.now(tz).date()
        # today = datetime(2025, 9, 1).date()  # Test ngày lễ 2/9/2025
        CalendarLeave = self.env["resource.calendar.leaves"]
        Employee = self.env["hr.employee"]
        Attendance = self.env["hr.attendance"]

        holidays = CalendarLeave.search([("resource_id", "=", False)])
        for holiday in holidays:
            date_from_local = holiday.date_from.astimezone(tz).date()
            if date_from_local != today:
                continue
            employees = Employee.search([("work_status", "=", "working")])
            if not employees:
                continue
            start_date = holiday.date_from.astimezone(tz).date()
            end_date = holiday.date_to.astimezone(tz).date()
            delta = (end_date - start_date).days + 1

            # === Lấy tất cả attendance đã tồn tại trong khoảng ngày lễ ===
            date_start_utc = (
                tz.localize(datetime.combine(start_date, datetime.min.time()))
                .astimezone(pytz.UTC)
                .replace(tzinfo=None)
            )
            date_end_utc = (
                tz.localize(datetime.combine(end_date, datetime.max.time()))
                .astimezone(pytz.UTC)
                .replace(tzinfo=None)
            )
            existing_attendances = Attendance.search(
                [
                    ("employee_id", "in", employees.ids),
                    ("check_in", ">=", date_start_utc),
                    ("check_in", "<=", date_end_utc),
                ]
            )

            # Map (employee_id, date) -> True
            existing_map = {
                (
                    att.employee_id.id,
                    att.check_in.replace(tzinfo=pytz.UTC).astimezone(tz).date(),
                ): True
                for att in existing_attendances
            }

            vals_list = []
            for d in range(delta):
                att_date = start_date + timedelta(days=d)
                local_dt = tz.localize(datetime.combine(att_date, datetime.min.time()))
                utc_dt = local_dt.astimezone(pytz.UTC).replace(tzinfo=None)
                for emp in employees:
                    if emp.onboard_time and emp.onboard_time > att_date:
                        continue
                    if existing_map.get((emp.id, att_date)):
                        continue
                    vals_list.append(
                        {
                            "employee_id": emp.id,
                            "check_in": utc_dt,
                            "check_out": utc_dt,
                        }
                    )
            if vals_list:
                Attendance.create(vals_list)
