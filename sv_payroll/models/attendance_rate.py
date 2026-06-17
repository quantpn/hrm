from odoo import fields, models


class AttendanceRate(models.Model):
    _name = "attendance.rate"
    _description = "Attendance Rate"

    payslip_id = fields.Many2one("hr.payslip", string="Payslip")
    date = fields.Date("Date")
    week_of_day = fields.Char("Week of Day")
    working_schedule = fields.Selection(
        [("work", "Work"), ("off", "Off")], "Working Schedule"
    )
    public_holiday = fields.Boolean("Public Holiday")
    checkin_work_entry = fields.Datetime("Checkin Work Entries")
    checkout_work_entry = fields.Datetime("Checkout Work Entries")
    checkin_attendance = fields.Datetime("Attendance Checkin")
    checkout_attendance = fields.Datetime("Attendance Checkout")
    checkin_work_entry_time = fields.Float("Checkin Work Entry Time")
    checkout_work_entry_time = fields.Float("Checkout Work Entry Time")
    checkin_attendance_time = fields.Float("Checkin Attendance Time")
    checkout_attendance_time = fields.Float("Checkout Attendance Time")
    work_entry_type = fields.Char("Work Entry Type")
    work_entry_ids = fields.Many2many("hr.work.entry", string="Work Entries")
    qcc = fields.Boolean("Forgot to clockin", default=False)

    late_early = fields.Selection(
        [("late", "Late"), ("early", "Early"), ("late_early", "Late Early")],
        "Late Early",
    )
    block_late = fields.Integer("Block Late", default=0)
    block_early = fields.Integer("Block Early", default=0)
    day_off_without_pay = fields.Float("Day Off Without Pay", default=0)
    day_off_with_pay = fields.Float("Day Off With Pay", default=0)
    meal_allowance = fields.Float("Meal Allowance", default=0)
    attendance_points = fields.Float("Attendance Points", default=0)
    regular_working = fields.Float("Regular Working", default=0)
    rest_day_overtime = fields.Float("Rest Day Overtime", default=0)
    holiday_overtime = fields.Float("Holiday Overtime", default=0)
    minutes_late_early = fields.Float("Minutes Late Early", default=0)
    worked_hours_ot_sat_sun = fields.Float("Worked Hours OT Sat Sun", default=0)
    worked_hours_ot_daily = fields.Float("Worked Hours OT Daily", default=0)
