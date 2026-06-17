from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from collections import Counter


class ResourceCalendar(models.Model):
    _name = "resource.calendar"
    _inherit = ["resource.calendar", "mail.thread", "mail.activity.mixin"]

    description = fields.Text("Description")
    dayof_week = fields.Selection(
        [
            ("0", "Monday"),
            ("1", "Tuesday"),
            ("2", "Wednesday"),
            ("3", "Thursday"),
            ("4", "Friday"),
            ("5", "Saturday"),
            ("6", "Sunday"),
        ],
        "Day of Week",
        index=True,
        default="5",
    )
    dayoff_time = fields.Integer("Day Off Time", default=2)
    number_work = fields.Float("Ngày công quy đổi", default=1, tracking=True)
    flexible_attendance = fields.Float(
        "Giờ chấm công được linh hoạt", default=0, tracking=True
    )
    break_minutes = fields.Float("Số phút nghỉ ăn ca", default=0, tracking=True)
    calendar_id = fields.Many2one("resource.calendar", "Ca tương đương", tracking=True)
    is_morning_shift = fields.Boolean("Ca sáng", default=False, tracking=True)
    is_afternoon_shift = fields.Boolean("Ca chiều", default=False, tracking=True)
    is_full_shift = fields.Boolean("Ca full", default=False, tracking=True)
    applicable_job_ids = fields.Many2many(
        "hr.job",
        "job_resource_calendar_rel",
        "calendar_id",
        "job_id",
        string="Chức danh áp dụng",
        help="Nếu để trống, ca này áp dụng cho tất cả chức danh.",
    )
    day_0_hour_from = fields.Float(
        "T2 Làm việc từ", compute="compute_day_hour_from", store=True
    )
    day_1_hour_from = fields.Float(
        "T3 Làm việc từ", compute="compute_day_hour_from", store=True
    )
    day_2_hour_from = fields.Float(
        "T4 Làm việc từ", compute="compute_day_hour_from", store=True
    )
    day_3_hour_from = fields.Float(
        "T5 Làm việc từ", compute="compute_day_hour_from", store=True
    )
    day_4_hour_from = fields.Float(
        "T6 Làm việc từ", compute="compute_day_hour_from", store=True
    )
    day_5_hour_from = fields.Float(
        "T7 Làm việc từ", compute="compute_day_hour_from", store=True
    )
    day_6_hour_from = fields.Float(
        "CN Làm việc từ", compute="compute_day_hour_from", store=True
    )

    day_0_hour_to = fields.Float(
        "T2 Làm việc đến", compute="compute_day_hour_to", store=True
    )
    day_1_hour_to = fields.Float(
        "T3 Làm việc đến", compute="compute_day_hour_to", store=True
    )
    day_2_hour_to = fields.Float(
        "T4 Làm việc đến", compute="compute_day_hour_to", store=True
    )
    day_3_hour_to = fields.Float(
        "T5 Làm việc đến", compute="compute_day_hour_to", store=True
    )
    day_4_hour_to = fields.Float(
        "T6 Làm việc đến", compute="compute_day_hour_to", store=True
    )
    day_5_hour_to = fields.Float(
        "T7 Làm việc đến", compute="compute_day_hour_to", store=True
    )
    day_6_hour_to = fields.Float(
        "CN Làm việc đến", compute="compute_day_hour_to", store=True
    )

    day_0_minutes_work = fields.Float(
        "T2 số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_0_minutes_rest = fields.Float(
        "T2 số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    day_1_minutes_work = fields.Float(
        "T3 số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_1_minutes_rest = fields.Float(
        "T3 số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    day_2_minutes_work = fields.Float(
        "T4 số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_2_minutes_rest = fields.Float(
        "T4 số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    day_3_minutes_work = fields.Float(
        "T5 số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_3_minutes_rest = fields.Float(
        "T5 số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    day_4_minutes_work = fields.Float(
        "T6 số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_4_minutes_rest = fields.Float(
        "T6 số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    day_5_minutes_work = fields.Float(
        "T7 số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_5_minutes_rest = fields.Float(
        "T7 số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    day_6_minutes_work = fields.Float(
        "CN số phút làm việc", compute="compute_day_minutes_work", store=True
    )
    day_6_minutes_rest = fields.Float(
        "CN số phút nghỉ", compute="compute_day_minutes_work", store=True
    )
    display_name = fields.Char(compute="_compute_display_name", store=True)

    day_0_hours_work = fields.Float(
        "T2 công quy đổi", compute="compute_day_hours_work", store=True
    )
    day_1_hours_work = fields.Float(
        "T3 công quy đổi", compute="compute_day_hours_work", store=True
    )
    day_2_hours_work = fields.Float(
        "T4 công quy đổi", compute="compute_day_hours_work", store=True
    )
    day_3_hours_work = fields.Float(
        "T5 công quy đổi", compute="compute_day_hours_work", store=True
    )
    day_4_hours_work = fields.Float(
        "T6 công quy đổi", compute="compute_day_hours_work", store=True
    )
    day_5_hours_work = fields.Float(
        "T7 công quy đổi", compute="compute_day_hours_work", store=True
    )
    day_6_hours_work = fields.Float(
        "CN công quy đổi", compute="compute_day_hours_work", store=True
    )

    max_daily_work_hours = fields.Float(
        string="Số giờ phải làm tối đa trong ngày",
        compute="_compute_max_daily_work_hours",
        store=True,
    )
    has_morning_afternoon_shift = fields.Boolean(
        string="Có phân ca sáng chiều",
        compute="_compute_has_morning_afternoon_shift",
        store=True,
    )

    @api.depends("attendance_ids", "attendance_ids.dayofweek")
    def _compute_has_morning_afternoon_shift(self):
        for rec in self:
            # Lấy tất cả dayofweek trong attendance_ids
            days = rec.attendance_ids.mapped("dayofweek")
            # Đếm số lần xuất hiện của từng dayofweek
            day_counts = Counter(days)
            # Nếu có bất kỳ ngày nào có > 1 dòng => có phân ca sáng chiều
            rec.has_morning_afternoon_shift = any(
                count > 1 for count in day_counts.values()
            )

    @api.depends(
        "day_0_minutes_work",
        "day_1_minutes_work",
        "day_2_minutes_work",
        "day_3_minutes_work",
        "day_4_minutes_work",
        "day_5_minutes_work",
        "day_6_minutes_work",
    )
    def _compute_max_daily_work_hours(self):
        for rec in self:
            daily_minutes = [
                rec.day_0_minutes_work,
                rec.day_1_minutes_work,
                rec.day_2_minutes_work,
                rec.day_3_minutes_work,
                rec.day_4_minutes_work,
                rec.day_5_minutes_work,
                rec.day_6_minutes_work,
            ]
            rec.max_daily_work_hours = max(daily_minutes) / 60 if daily_minutes else 0.0

    @api.depends(
        "attendance_ids",
        "attendance_ids.dayofweek",
        "attendance_ids.day_period",
        "attendance_ids.hour_from",
        "attendance_ids.hour_to",
        "number_work",
    )
    def compute_day_hours_work(self):
        for rec in self:
            rec.day_0_hours_work = rec.day_1_hours_work = rec.day_2_hours_work = 0.0
            rec.day_3_hours_work = rec.day_4_hours_work = rec.day_5_hours_work = (
                rec.day_6_hours_work
            ) = 0.0
            for dow in range(7):
                slots = rec.attendance_ids.filtered(
                    lambda a, d=dow: a.dayofweek == str(d)
                )
                if slots:
                    total_days = sum(slots.mapped("duration_days")) * rec.number_work
                    setattr(rec, f"day_{dow}_hours_work", total_days)

    @api.depends("name", "day_0_hour_from", "day_0_hour_to")
    def _compute_display_name(self):
        for rec in self:
            if rec.day_0_hour_from is not None and rec.day_0_hour_to is not None:

                def float_to_time(f):
                    h, m = divmod(int(round(f * 60)), 60)
                    return f"{h:02d}:{m:02d}"

                from_time = float_to_time(rec.day_0_hour_from)
                to_time = float_to_time(rec.day_0_hour_to)
                rec.display_name = f"{rec.name} ({from_time} - {to_time})"
            else:
                rec.display_name = rec.name

    @api.depends(
        "attendance_ids", "attendance_ids.hour_from", "attendance_ids.dayofweek"
    )
    def compute_day_hour_from(self):
        for rec in self:
            monday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "0"
            )
            if monday_attendances:
                min_hour_from = min(monday_attendances.mapped("hour_from"))
                rec.day_0_hour_from = min_hour_from
            else:
                rec.day_0_hour_from = 0.0
            tuesday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "1"
            )
            if tuesday_attendances:
                min_hour_from = min(tuesday_attendances.mapped("hour_from"))
                rec.day_1_hour_from = min_hour_from
            else:
                rec.day_1_hour_from = 0.0
            wednesday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "2"
            )
            if wednesday_attendances:
                min_hour_from = min(wednesday_attendances.mapped("hour_from"))
                rec.day_2_hour_from = min_hour_from
            else:
                rec.day_2_hour_from = 0.0
            thursday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "3"
            )
            if thursday_attendances:
                min_hour_from = min(thursday_attendances.mapped("hour_from"))
                rec.day_3_hour_from = min_hour_from
            else:
                rec.day_3_hour_from = 0.0
            friday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "4"
            )
            if friday_attendances:
                min_hour_from = min(friday_attendances.mapped("hour_from"))
                rec.day_4_hour_from = min_hour_from
            else:
                rec.day_4_hour_from = 0.0
            saturday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "5"
            )
            if saturday_attendances:
                min_hour_from = min(saturday_attendances.mapped("hour_from"))
                rec.day_5_hour_from = min_hour_from
            else:
                rec.day_5_hour_from = 0.0
            sunday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "6"
            )
            if sunday_attendances:
                min_hour_from = min(sunday_attendances.mapped("hour_from"))
                rec.day_6_hour_from = min_hour_from
            else:
                rec.day_6_hour_from = 0.0

    @api.depends("attendance_ids", "attendance_ids.hour_to", "attendance_ids.dayofweek")
    def compute_day_hour_to(self):
        for rec in self:
            monday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "0"
            )
            if monday_attendances:
                max_hour_to = max(monday_attendances.mapped("hour_to"))
                rec.day_0_hour_to = max_hour_to
            else:
                rec.day_0_hour_to = 0.0
            tuesday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "1"
            )
            if tuesday_attendances:
                max_hour_to = max(tuesday_attendances.mapped("hour_to"))
                rec.day_1_hour_to = max_hour_to
            else:
                rec.day_1_hour_to = 0.0
            wednesday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "2"
            )
            if wednesday_attendances:
                max_hour_to = max(wednesday_attendances.mapped("hour_to"))
                rec.day_2_hour_to = max_hour_to
            else:
                rec.day_2_hour_to = 0.0
            thursday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "3"
            )
            if thursday_attendances:
                max_hour_to = max(thursday_attendances.mapped("hour_to"))
                rec.day_3_hour_to = max_hour_to
            else:
                rec.day_3_hour_to = 0.0
            friday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "4"
            )
            if friday_attendances:
                max_hour_to = max(friday_attendances.mapped("hour_to"))
                rec.day_4_hour_to = max_hour_to
            else:
                rec.day_4_hour_to = 0.0
            saturday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "5"
            )
            if saturday_attendances:
                max_hour_to = max(saturday_attendances.mapped("hour_to"))
                rec.day_5_hour_to = max_hour_to
            else:
                rec.day_5_hour_to = 0.0
            sunday_attendances = rec.attendance_ids.filtered(
                lambda a: a.dayofweek == "6"
            )
            if sunday_attendances:
                max_hour_to = max(sunday_attendances.mapped("hour_to"))
                rec.day_6_hour_to = max_hour_to
            else:
                rec.day_6_hour_to = 0.0

    @api.depends(
        "attendance_ids",
        "attendance_ids.hour_from",
        "attendance_ids.hour_to",
        "attendance_ids.dayofweek",
        "attendance_ids.day_period",
    )
    def compute_day_minutes_work(self):
        def compute_for_day(att_slots):
            """Trả về (work_minutes, rest_minutes) cho 1 ngày dựa trên các attendance slot"""
            if not att_slots:
                return 0.0, 0.0
            work_minutes = 0.0
            rest_minutes = 0.0
            for slot in att_slots:
                # bảo vệ None
                hf = float(slot.hour_from or 0.0)
                ht = float(slot.hour_to or 0.0)
                if ht <= hf:
                    # ignore slot không hợp lệ
                    continue
                minutes = (ht - hf) * 60.0
                if slot.day_period == "lunch":
                    rest_minutes += minutes
                else:
                    work_minutes += minutes
            # không để âm
            return max(work_minutes, 0.0), max(rest_minutes, 0.0)

        for rec in self:
            # map dayofweek '0'..'6' to fields day_0_minutes_work, day_0_minutes_rest ...
            # list of tuples: (day_index, field_work_name, field_rest_name)
            mapping = [
                (0, "day_0_minutes_work", "day_0_minutes_rest"),
                (1, "day_1_minutes_work", "day_1_minutes_rest"),
                (2, "day_2_minutes_work", "day_2_minutes_rest"),
                (3, "day_3_minutes_work", "day_3_minutes_rest"),
                (4, "day_4_minutes_work", "day_4_minutes_rest"),
                (5, "day_5_minutes_work", "day_5_minutes_rest"),
                (6, "day_6_minutes_work", "day_6_minutes_rest"),
            ]

            # group attendance_ids by dayofweek to avoid repeated filtering
            slots_by_day = {
                str(i): rec.attendance_ids.filtered(
                    lambda a, i=i: a.dayofweek == str(i)
                )
                for i in range(7)
            }

            for day_index, work_field, rest_field in mapping:
                att_slots = (
                    slots_by_day.get(str(day_index))
                    or self.env["resource.calendar.attendance"]
                )
                work_min, rest_min = compute_for_day(att_slots)
                setattr(rec, work_field, work_min)
                setattr(rec, rest_field, rest_min)

    @api.constrains("name")
    def _check_unique_name(self):
        for rec in self:
            domain = [("name", "=", rec.name)]
            if rec.id:
                domain.append(("id", "!=", rec.id))
            if self.search_count(domain):
                raise ValidationError("Tên ca làm phải là duy nhất!")

    def unlink(self):
        for calendar in self:
            linked_models = {
                "hr.employee": "resource_calendar_id",
                "hr.contract": "resource_calendar_id",
            }

            for model_name, field_name in linked_models.items():
                Model = self.env[model_name]
                count = Model.search_count([(field_name, "=", calendar.id)])
                if count > 0:
                    raise ValidationError(
                        _("Không thể xóa ca làm việc '%s' vì đang được sử dụng !")
                        % (calendar.name)
                    )

        return super().unlink()

    @api.model
    def get_infor_calendar(self):
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            return []
        job = employee.job_id.sudo()
        calendars = job.resource_calendar_ids
        return [{"id": cal.id, "display_name": cal.display_name} for cal in calendars]
