import pytz
from odoo import api, models, fields, _
from datetime import datetime, time, timedelta, date
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)


class HrLeave(models.Model):
    _inherit = "hr.leave"

    attendance_id = fields.Many2one(
        "hr.attendance",
        string="Bản ghi chấm công",
        compute="compute_attendance_id",
        store=True,
    )
    compensation_work_normal = fields.Float(
        string="Công ngày thường còn lại",
        compute="compute_compensation_work_normal",
        digits=(16, 2),
        store=True,
        help="Công chuẩn trừ đi công ngày thường.",
    )
    number_work = fields.Float(
        "Số ngày công thực tế",
        help="Chỉ dùng cho loại quỹ nghỉ bù, nghỉ k lương",
        compute="compute_number_work",
        store=True,
        digits=(16, 2),
    )
    off_process_ids = fields.One2many(
        "off.process", "leave_id", string="Quá trình nghỉ", readonly=True
    )

    @api.depends("attendance_id")
    def compute_compensation_work_normal(self):
        for rec in self:
            rec.compensation_work_normal = (
                rec.attendance_id.compensation_work_normal if rec.attendance_id else 0.0
            )

    @api.depends("employee_id", "request_date_from")
    def compute_attendance_id(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        for rec in self:
            rec.attendance_id = False
            # if rec.type and rec.type != 'leave':
            #     continue

            if not rec.employee_id or not rec.request_date_from:
                continue

            local_start = tz.localize(datetime.combine(rec.request_date_from, time.min))
            local_end = tz.localize(datetime.combine(rec.request_date_from, time.max))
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

    @api.depends("real_number_work", "compensation_work_normal")
    def compute_number_work(self):
        for rec in self:
            rec.number_work = rec.real_number_work
            code = (
                rec.holiday_status_id.x_leave_type_code if rec.holiday_status_id else ""
            )
            if code in ("KL", "NB", "P") and rec.attendance_id:
                rec.number_work = min(
                    rec.compensation_work_normal, rec.real_number_work
                )

    def action_recompute_all_leave_fields(self):
        leaves = self.env["hr.leave"].search([("state", "=", "validate")])
        for leave in leaves:
            leave._compute_duration()
            leave._compute_duration_display()
            leave.compute_day_type()
            leave.compute_coefficient()
            leave._compute_number_work_hours()
            leave.compute_real_number_work()
            leave._compute_resource_calendar_id()
            leave.compute_attendance_id()
            leave.compute_number_work()

    @api.depends(
        "request_date_from_period",
        "request_hour_from",
        "request_hour_to",
        "request_date_from",
        "request_date_to",
        "request_unit_half",
        "request_unit_hours",
        "employee_id",
        "resource_calendar_id",
    )
    def _compute_date_from_to(self):
        """
        Ghi đè hàm tính toán date_from và date_to để cập nhật theo lịch làm việc resource_calendar_id.
        """
        super()._compute_date_from_to()

    def action_recompute_fields(self):
        self._compute_date_from_to()
        self._compute_duration()
        self._compute_duration_display()
        self.compute_day_type()
        self.compute_coefficient()
        self._compute_number_work_hours()
        self.compute_real_number_work()
        self._compute_resource_calendar_id()
        self.compute_attendance_id()
        self.compute_number_work()
        self.compute_compensation_work_normal()
        if self.state == "validate":
            self.update_or_create_attendance()

    def update_or_create_attendance(self):
        Attendance = self.env["hr.attendance"]
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        # today = date.today()
        aggregated = {}
        rec_code = (
            self.holiday_status_id.x_leave_type_code if self.holiday_status_id else ""
        )
        # trường hợp đơn nghỉ phép dài ngày
        if self.number_of_days > 1:
            leave_dates = [
                self.request_date_from + timedelta(days=i)
                for i in range((self.request_date_to - self.request_date_from).days + 1)
            ]
            for current_date in leave_dates:
                key = (self.employee_id.id, current_date)
                if key not in aggregated:
                    day_start = datetime.combine(current_date, datetime.min.time())
                    day_end = datetime.combine(current_date, datetime.max.time())
                    work_data = self.employee_id._get_work_days_data_batch(
                        day_start, day_end, compute_leaves=False
                    )[self.employee_id.id]
                    day_amount = work_data.get("days", 0.0)

                    aggregated[key] = {
                        "employee_id": self.employee_id.id,
                        "attendance_date": current_date,
                        "leave_day": 0,
                        "unpaid_day": 0,
                        "sick_day": 0,
                        "maternity_day": 0,
                        "leave_hours_used": 0,
                        "leave_work": 0,
                        "off_day": 0,
                    }
                    if rec_code == "P":
                        aggregated[key]["leave_day"] += day_amount
                    elif rec_code == "KL":
                        aggregated[key]["unpaid_day"] += day_amount
                    elif rec_code == "OM":
                        aggregated[key]["sick_day"] += day_amount
                    # elif rec_code == 'TS':
                    #     aggregated[key]['maternity_day'] += 1
                    elif rec_code == "NB":
                        aggregated[key]["leave_hours_used"] += (
                            self.leave_hours / self.number_work
                            if self.number_work
                            else 0
                        )
                        aggregated[key]["leave_work"] += min(self.number_work, 1)
                    elif rec_code in ("NC", "NT", "SN", "NCC", "DL"):
                        aggregated[key]["off_day"] += day_amount

        # trường hợp đơn nghỉ phép <= 1 ngày thì tìm xem ngày đó có nhiều đơn nghỉ phép khác không
        else:
            current_date = self.request_date_from
            leaves = self.env["hr.leave"].search(
                [
                    ("employee_id", "=", self.employee_id.id),
                    ("state", "=", "validate"),
                    ("type", "in", ["leave", False]),
                    "|",
                    ("request_date_to", "=", False),
                    ("request_date_to", "=", current_date),
                    ("request_date_from", "=", current_date),
                ]
            )
            for leave in leaves:
                if not (
                    leave.request_date_from
                    and leave.request_date_to
                    and leave.employee_id
                ):
                    continue

                code = (
                    leave.holiday_status_id.x_leave_type_code
                    if leave.holiday_status_id
                    else ""
                )
                key = (leave.employee_id.id, current_date)
                if key not in aggregated:
                    aggregated[key] = {
                        "employee_id": leave.employee_id.id,
                        "attendance_date": current_date,
                        "leave_day": 0,
                        "unpaid_day": 0,
                        "sick_day": 0,
                        "maternity_day": 0,
                        "leave_hours_used": 0,
                        "leave_work": 0,
                        "off_day": 0,
                    }
                if code == "P":
                    aggregated[key]["leave_day"] += min(leave.number_work, 1)
                elif code == "KL":
                    aggregated[key]["unpaid_day"] += min(leave.number_work, 1)
                elif code == "OM":
                    aggregated[key]["sick_day"] += min(leave.number_work, 1)
                # elif code == 'TS':
                #     aggregated[key]['maternity_day'] += min(leave.number_work, 1)
                elif code == "NB":
                    aggregated[key]["leave_hours_used"] += leave.leave_hours
                    aggregated[key]["leave_work"] += leave.number_work
                elif code in ("NC", "NT", "SN", "NCC", "DL"):
                    aggregated[key]["off_day"] += min(leave.number_work, 1)

        for (emp_id, att_date), vals in aggregated.items():
            local_dt = tz.localize(datetime.combine(att_date, datetime.min.time()))
            utc_dt = local_dt.astimezone(pytz.UTC).replace(tzinfo=None)

            att = Attendance.search(
                [
                    ("employee_id", "=", emp_id),
                    ("attendance_date", "=", att_date),
                ],
                limit=1,
            )

            if att:
                vals["leave_day"] = min(1, vals["leave_day"])
                vals["unpaid_day"] = min(1, vals["unpaid_day"])
                vals["sick_day"] = min(1, vals["sick_day"])
                vals["maternity_day"] = min(1, vals["maternity_day"])
                vals["off_day"] = min(1, vals["off_day"])
                vals["leave_hours_used"] = vals["leave_hours_used"]
                vals["leave_work"] = vals["leave_work"]
                att.write(vals)
            else:
                # if att_date <= today:
                create_vals = {
                    "employee_id": emp_id,
                    "attendance_date": att_date,
                    "check_in": utc_dt,
                    "check_out": utc_dt,
                    "leave_day": 0,
                    "unpaid_day": 0,
                    "sick_day": 0,
                    "maternity_day": 0,
                    "leave_hours_used": 0,
                    "leave_work": 0,
                    "off_day": 0,
                }

                if rec_code == "P":
                    create_vals["leave_day"] = min(1, vals["leave_day"])
                elif rec_code == "KL":
                    create_vals["unpaid_day"] = min(1, vals["unpaid_day"])
                elif rec_code == "OM":
                    create_vals["sick_day"] = min(1, vals["sick_day"])
                elif rec_code == "TS":
                    continue
                    # create_vals['maternity_day'] = min(1, vals['maternity_day'])
                elif rec_code == "NB":
                    leave_hours_used = (
                        vals["leave_hours_used"] / vals["leave_work"]
                        if vals["leave_work"]
                        else 0
                    )
                    create_vals["leave_hours_used"] = leave_hours_used
                    create_vals["leave_work"] = vals["leave_work"]
                elif rec_code in ("NC", "NT", "SN", "NCC", "DL"):
                    create_vals["off_day"] = min(1, vals["off_day"])
                Attendance.create(create_vals)

    @api.model
    def update_or_create_attendance_once(self):
        """Hàm Cron duyệt tất cả đơn phép để đồng bộ chấm công"""
        Attendance = self.env["hr.attendance"]
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        target_date = fields.Date.from_string("2026-02-12")
        leaves = self.env["hr.leave"].search(
            [
                ("state", "=", "validate"),
                ("type", "in", ["leave", False]),
                ("request_date_to", ">=", target_date),
            ]
        )
        aggregated = {}
        # 1. BƯỚC GOM NHÓM
        for leave in leaves:
            if not (
                leave.request_date_from and leave.request_date_to and leave.employee_id
            ):
                continue

            rec_code = (
                leave.holiday_status_id.x_leave_type_code
                if leave.holiday_status_id
                else ""
            )

            # Lấy danh sách ngày
            leave_dates = []
            if leave.number_of_days > 1:
                days_count = (leave.request_date_to - leave.request_date_from).days + 1
                leave_dates = [
                    leave.request_date_from + timedelta(days=i)
                    for i in range(days_count)
                ]
            else:
                leave_dates = [leave.request_date_from]

            for current_date in leave_dates:
                key = (leave.employee_id.id, current_date)
                if key not in aggregated:
                    aggregated[key] = {
                        "employee_id": leave.employee_id.id,
                        "attendance_date": current_date,
                        "rec_code": rec_code,  # <-- LƯU LẠI MÃ PHÉP ĐỂ DÙNG CHO PHẦN CREATE
                        "leave_day": 0.0,
                        "unpaid_day": 0.0,
                        "sick_day": 0.0,
                        "maternity_day": 0.0,
                        "leave_hours_used": 0.0,
                        "leave_work": 0.0,
                        "off_day": 0.0,
                    }

                # Lấy số lượng ngày
                day_amount = 0.0
                if leave.number_of_days > 1:
                    day_start = datetime.combine(current_date, datetime.min.time())
                    day_end = datetime.combine(current_date, datetime.max.time())
                    work_data = leave.employee_id._get_work_days_data_batch(
                        day_start, day_end, compute_leaves=False
                    ).get(leave.employee_id.id, {})
                    day_amount = work_data.get("days", 0.0)
                else:
                    day_amount = min(leave.number_work, 1)
                # Cộng dồn
                if rec_code == "P":
                    aggregated[key]["leave_day"] += day_amount
                elif rec_code == "KL":
                    aggregated[key]["unpaid_day"] += day_amount
                elif rec_code == "OM":
                    aggregated[key]["sick_day"] += day_amount
                elif rec_code == "TS":
                    aggregated[key]["maternity_day"] += day_amount
                elif rec_code == "NB":
                    aggregated[key]["leave_hours_used"] += (
                        leave.leave_hours / leave.number_work
                    )
                    aggregated[key]["leave_work"] += min(leave.number_work, 1)
                elif rec_code in ("NC", "NT", "SN", "NCC", "DL"):
                    aggregated[key]["off_day"] += day_amount

        if not aggregated:
            return
        # 2. TÌM CHẤM CÔNG CŨ
        emp_ids = list({k[0] for k in aggregated})
        min_date = min(k[1] for k in aggregated)
        max_date = max(k[1] for k in aggregated)
        existing_atts = Attendance.search(
            [
                ("employee_id", "in", emp_ids),
                ("attendance_date", ">=", min_date),
                ("attendance_date", "<=", max_date),
            ]
        )
        existing_att_map = {
            (att.employee_id.id, att.attendance_date): att for att in existing_atts
        }
        to_create = []

        # 3. THỰC THI GHI DỮ LIỆU
        for key, vals in aggregated.items():
            emp_id, att_date = key
            att = existing_att_map.get(key)
            # Lấy lại mã phép của ngày này
            rec_code = vals["rec_code"]
            v_leave = min(1, vals["leave_day"])
            v_unpaid = min(1, vals["unpaid_day"])
            v_sick = min(1, vals["sick_day"])
            v_mat = min(1, vals["maternity_day"])
            v_off = min(1, vals["off_day"])
            if att:
                # Update (Y hệt hàm gốc)
                att.write(
                    {
                        "leave_day": v_leave,
                        "unpaid_day": v_unpaid,
                        "sick_day": v_sick,
                        "maternity_day": v_mat,
                        "off_day": v_off,
                        "leave_hours_used": vals["leave_hours_used"],
                        "leave_work": vals["leave_work"],
                    }
                )
            else:
                # Create (Giữ cấu trúc if...elif... y hệt hàm gốc)
                local_dt = tz.localize(datetime.combine(att_date, datetime.min.time()))
                utc_dt = local_dt.astimezone(pytz.UTC).replace(tzinfo=None)
                create_vals = {
                    "employee_id": emp_id,
                    "attendance_date": att_date,
                    "check_in": utc_dt,
                    "check_out": utc_dt,
                    "leave_day": 0,
                    "unpaid_day": 0,
                    "sick_day": 0,
                    "maternity_day": 0,
                    "leave_hours_used": 0,
                    "leave_work": 0,
                    "off_day": 0,
                }

                if rec_code == "P":
                    create_vals["leave_day"] = v_leave
                elif rec_code == "KL":
                    create_vals["unpaid_day"] = v_unpaid
                elif rec_code == "OM":
                    create_vals["sick_day"] = v_sick
                elif rec_code == "TS":
                    continue  # GIỮ NGUYÊN LỆNH NÀY THEO Ý BẠN!
                elif rec_code == "NB":
                    leave_hours_used = (
                        vals["leave_hours_used"] / vals["leave_work"]
                        if vals["leave_work"]
                        else 0
                    )
                    create_vals["leave_hours_used"] = leave_hours_used
                    create_vals["leave_work"] = vals["leave_work"]
                elif rec_code in ("NC", "NT", "SN", "NCC", "DL"):
                    create_vals["off_day"] = v_off

                to_create.append(create_vals)

        # 4. TẠO MỚI HÀNG LOẠT (Bảo vệ DB)
        if to_create:
            batch_size = 200
            for i in range(0, len(to_create), batch_size):
                Attendance.create(to_create[i : i + batch_size])
            self.env.cr.commit()
            self.env.invalidate_all()

    def action_recompute_attendance_overtime(self):
        """tính lại chấm công cho trường hợp hủy đề xuất tăng ca"""
        self.ensure_one()
        attendance = self.env["hr.attendance"].search(
            [
                ("employee_id", "=", self.employee_id.id),
                ("attendance_date", "=", self.request_date_from),
            ],
            limit=1,
        )
        if attendance:
            attendance._action_recompute_fields()

    def update_attendance_when_cancel_leave(self):
        Attendance = self.env["hr.attendance"]
        aggregated = {}
        # trường hợp đơn nghỉ phép dài ngày
        if self.number_of_days > 1:
            code = (
                self.holiday_status_id.x_leave_type_code
                if self.holiday_status_id
                else ""
            )
            leave_dates = [
                self.request_date_from + timedelta(days=i)
                for i in range((self.request_date_to - self.request_date_from).days + 1)
            ]
            for current_date in leave_dates:
                key = (self.employee_id.id, current_date)
                if key not in aggregated:
                    aggregated[key] = {
                        "employee_id": self.employee_id.id,
                        "attendance_date": current_date,
                    }
                    if code == "P":
                        aggregated[key]["leave_day"] = 0
                    elif code == "KL":
                        aggregated[key]["unpaid_day"] = 0
                    elif code == "OM":
                        aggregated[key]["sick_day"] = 0
                    # elif code == 'TS':
                    #     aggregated[key]['maternity_day'] = 0
                    # elif code == 'NB':
                    #     aggregated[key]['leave_hours_used'] = self.leave_hours
                    #     aggregated[key]['leave_work'] = self.number_work
                    elif code in ("NC", "NT", "SN", "NCC", "DL"):
                        aggregated[key]["off_day"] = 0

        # trường hợp đơn nghỉ phép <= 1 ngày thì tìm xem ngày đó có nhiều đơn nghỉ phép khác không
        else:
            current_date = self.request_date_from
            leaves = self.env["hr.leave"].search(
                [
                    ("employee_id", "=", self.employee_id.id),
                    ("state", "=", "validate"),
                    ("type", "in", ["leave", False]),
                    "|",
                    ("request_date_to", "=", False),
                    ("request_date_to", "=", current_date),
                    ("request_date_from", "=", current_date),
                ]
            )
            for leave in leaves:
                if not (
                    leave.request_date_from
                    and leave.request_date_to
                    and leave.employee_id
                ):
                    continue

                code = (
                    leave.holiday_status_id.x_leave_type_code
                    if leave.holiday_status_id
                    else ""
                )
                key = (leave.employee_id.id, current_date)
                if key not in aggregated:
                    aggregated[key] = {
                        "employee_id": leave.employee_id.id,
                        "attendance_date": current_date,
                        "leave_day": 0,
                        "unpaid_day": 0,
                        "sick_day": 0,
                        "maternity_day": 0,
                        "leave_hours_used": 0,
                        "leave_work": 0,
                        "off_day": 0,
                    }
                if code == "P":
                    aggregated[key]["leave_day"] += min(leave.number_work, 1)
                elif code == "KL":
                    aggregated[key]["unpaid_day"] += min(leave.number_work, 1)
                elif code == "OM":
                    aggregated[key]["sick_day"] += min(leave.number_work, 1)
                # elif code == 'TS':
                #     aggregated[key]['maternity_day'] += min(leave.number_work, 1)
                elif code == "NB":
                    aggregated[key]["leave_hours_used"] += leave.leave_hours
                    aggregated[key]["leave_work"] += leave.number_work
                elif code in ("NC", "NT", "SN", "NCC", "DL"):
                    aggregated[key]["off_day"] += min(leave.number_work, 1)
            if not leaves:
                key = (self.employee_id.id, current_date)
                code = (
                    self.holiday_status_id.x_leave_type_code
                    if self.holiday_status_id
                    else ""
                )
                aggregated[key] = {
                    "employee_id": self.employee_id.id,
                    "attendance_date": current_date,
                }
                if code == "P":
                    aggregated[key]["leave_day"] = 0
                elif code == "KL":
                    aggregated[key]["unpaid_day"] = 0
                elif code == "OM":
                    aggregated[key]["sick_day"] = 0
                # elif code == 'TS':
                #     aggregated[key]['maternity_day'] = 0
                elif code == "NB":
                    aggregated[key]["leave_hours_used"] = 0
                    aggregated[key]["leave_work"] = 0
                elif code in ("NC", "NT", "SN", "NCC", "DL"):
                    aggregated[key]["off_day"] = 0

        for (emp_id, att_date), vals in aggregated.items():
            att = Attendance.search(
                [
                    ("employee_id", "=", emp_id),
                    ("attendance_date", "=", att_date),
                ],
                limit=1,
            )

            if att:
                att.write(vals)

    def _cron_update_employee_work_status(self):
        """Cron job: tự động chuyển trạng thái làm việc của nhân viên dựa trên đơn nghỉ phép"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        today = datetime.now(tz).date()
        yesterday = today - timedelta(days=1)
        # BƯỚC 1: Tìm các đơn đang có hiệu lực hôm nay để chuyển sang trạng thái NGHỈ
        active_leaves = self.search(
            [
                ("request_date_from", "<=", today),
                ("request_date_to", ">=", today),
                ("state", "=", "validate"),
            ]
        )
        for leave in active_leaves:
            code = (
                leave.holiday_status_id.x_leave_type_code
                if leave.holiday_status_id
                else ""
            )
            status_mapping = {
                "OM": "sick_leave",
                "KLDH": "not_pay_leave",
                "TS": "maternity_leave",
            }
            if code in status_mapping:
                leave.employee_id.work_status = status_mapping[code]
        # BƯỚC 2: Tìm các đơn VỪA KẾT THÚC HÔM QUA để chuyển về ĐI LÀM
        finished_leaves = self.search(
            [("request_date_to", "=", yesterday), ("state", "=", "validate")]
        )
        for leave in finished_leaves:
            # Kiểm tra xem hôm nay họ có đơn nghỉ nào khác nối tiếp không. Nếu không có đơn nào khác cho ngày hôm nay mới chuyển về 'working'
            overlapping_leave = self.search(
                [
                    ("employee_id", "=", leave.employee_id.id),
                    ("request_date_from", "<=", today),
                    ("request_date_to", ">=", today),
                    ("state", "=", "validate"),
                    ("id", "!=", leave.id),
                ],
                limit=1,
            )
            if not overlapping_leave:
                leave.employee_id.work_status = "working"

    def create_off_process_and_update_employee(self):
        OffProcess = self.env["off.process"]
        for leave in self:
            code = (
                leave.holiday_status_id.x_leave_type_code
                if leave.holiday_status_id
                else ""
            )
            if code in ("OM", "KLDH", "TS"):
                OffProcess.create(
                    {
                        "employee_id": leave.employee_id.id,
                        "leave_id": leave.id,
                    }
                )
                if code == "KLDH":
                    self.env["work.status.history"].create(
                        {
                            "employee_id": leave.employee_id.id,
                            "start_date": leave.request_date_from,
                            "end_date": leave.request_date_to,
                            "new_work_status": "not_pay_leave",
                        }
                    )
                elif code == "TS":
                    self.env["work.status.history"].create(
                        {
                            "employee_id": leave.employee_id.id,
                            "start_date": leave.request_date_from,
                            "end_date": leave.request_date_to,
                            "new_work_status": "maternity_leave",
                        }
                    )
                elif code == "OM":
                    self.env["work.status.history"].create(
                        {
                            "employee_id": leave.employee_id.id,
                            "start_date": leave.request_date_from,
                            "end_date": leave.request_date_to,
                            "new_work_status": "sick_leave",
                        }
                    )

            if leave.request_date_from <= date.today():
                if code == "OM":
                    leave.employee_id.work_status = "sick_leave"
                if code == "KLDH":
                    leave.employee_id.work_status = "not_pay_leave"
                if code == "TS":
                    leave.employee_id.work_status = "maternity_leave"

    def create_mail_activity(self):
        """tạo nhắc lịch cho c and b về các đơn phép dài hạn đã hết, cập nhật hồ sơ nhân viên tình trạng nhân viên từ off về working"""
        print("create_mail_activity")

    def write(self, vals):
        res = super().write(vals)
        # if self._context.get('approval_ignore_write_check'):
        #     return res
        if "state" in vals:
            new_state = vals["state"]
            for record in self:
                if (
                    new_state in ("confirm", "refuse", "cancel")
                    and record.state == "validate"
                ):
                    if record.type in ("leave", False):
                        record.update_attendance_when_cancel_leave()
                    elif record.type == "overtime":
                        record.action_recompute_attendance_overtime()
                if new_state == "validate":
                    record.update_or_create_attendance()
                    record.create_off_process_and_update_employee()
                    # record.create_mail_activity()
        return res

    def _check_annual_leave_validity(self):
        """
        Kiểm tra số phép còn lại đối với loại phép 'P' (phép năm),
        trừ đi số ngày được phân bổ theo các tháng từ thời điểm nghỉ đến tháng hiện tại.
        """
        current_date = fields.Date.today()  # Năm/tháng hiện tại: 2026-05

        for leave in self:
            if leave.holiday_status_id.x_leave_type_code == "P":
                leave_date = leave.request_date_from or (
                    leave.date_from.date() if leave.date_from else None
                )

                if leave_date and (
                    leave_date.year < current_date.year
                    or (
                        leave_date.year == current_date.year
                        and leave_date.month < current_date.month
                    )
                ):
                    # Tính khoảng cách tháng giữa ngày xin nghỉ và tháng hiện tại
                    months_diff = (current_date.year - leave_date.year) * 12 + (
                        current_date.month - leave_date.month
                    )

                    allocations = self.env["hr.leave.allocation"].search(
                        [
                            ("employee_id", "=", leave.employee_id.id),
                            ("holiday_status_id", "=", leave.holiday_status_id.id),
                            ("state", "=", "validate"),
                        ]
                    )
                    total_allocation = sum(allocations.mapped("number_of_days"))

                    # Trừ đi số tháng chênh lệch thay vì cố định 1 ngày
                    adjusted_allocation = max(0, total_allocation - months_diff)

                    approved_leaves = self.env["hr.leave"].search(
                        [
                            ("employee_id", "=", leave.employee_id.id),
                            ("state", "=", "approved"),
                            ("holiday_status_id.x_leave_type_code", "=", "P"),
                            ("id", "!=", leave.id),
                        ]
                    )

                    total_leave_days = (
                        sum(approved_leaves.mapped("number_of_days"))
                        + leave.number_of_days
                    )

                    if total_leave_days > adjusted_allocation:
                        raise ValidationError(
                            _(
                                "Bạn không thể tạo đơn nghỉ cho tháng trước. Quỹ phép năm của các tháng trước đã bị điều chỉnh sau khi trừ đi số ngày phân bổ của các tháng gần đây."
                            )
                        )

    def _check_validity(self):
        """
        Ghi đè hàm kiểm tra tính hợp lệ của đơn nghỉ phép.
        Nếu context có 'no_check', bỏ qua các ValidationError.
        """
        if self.env.context.get("no_check"):
            return None
        # Gọi hàm kiểm tra quỹ phép năm
        self._check_annual_leave_validity()
        return super()._check_validity()

    def set_all_to_draft(self):
        for rec in self:
            rec.with_context(no_check=True).approval_set_to_draft()

    def admin_approval_submit(self):
        for rec in self:
            if rec.state != "confirm":
                continue
            rec.approval_submit()

    def action_refuse(self):
        res = super().action_refuse()
        self.update_attendance_when_cancel_leave()
        return res

    @api.model
    def get_list_leaves(self, **kwargs):
        """
        API mobile gọi để lấy danh sách nghỉ phép.
        """
        user_id = self._uid
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        state = kwargs.get("state")
        approve_hr_leave = kwargs.get("approve_hr_leave", False)
        filter_employee_id = kwargs.get("employee_id")
        domain = ["|", ("type", "=", "leave"), ("type", "=", False)]
        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not approve_hr_leave:
            domain.append(("employee_id", "=", employee.id))
        else:
            visible_employee_ids = (
                self.env["hr.employee"].search([("id", "!=", employee.id)]).ids
            )
            domain.append(("employee_id", "in", visible_employee_ids))
            if filter_employee_id:
                domain.append(("employee_id", "=", int(filter_employee_id)))
        if date_from:
            domain.append(("request_date_from", ">=", date_from))
        if date_to:
            domain.append(("request_date_from", "<=", date_to))
        if state:
            domain.append(("state", "=", state))
        need_approval = kwargs.get("need_approval", False)
        if need_approval:
            domain.append(("x_current_approver_ids", "in", [user_id]))

        leaves = self.search(
            domain, offset=offset, limit=limit, order="request_date_from desc, id desc"
        )
        total_count = self.search_count(domain)
        result = []

        for leave in leaves.sudo():
            next_step_data = {}
            current_progress = leave.x_approval_progress_ids.filtered(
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
                    "id": leave.id,
                    "name": leave.name if leave.name else "",
                    "employee_id": leave.employee_id.id,
                    "employee_name": leave.employee_id.name,
                    "employee_code": leave.employee_id.employee_code,
                    "state": leave.state if leave.state else "",
                    # "label_state": selection_dict.get(leave.state, ''),
                    "holiday_status_id": leave.holiday_status_id.id
                    if leave.holiday_status_id
                    else 0,
                    "holiday_status_name": leave.holiday_status_id.name
                    if leave.holiday_status_id
                    else "",
                    "date_from": self.to_vn_datetime(leave.date_from),
                    "date_to": self.to_vn_datetime(leave.date_to),
                    "request_date_from": leave.request_date_from,
                    "request_date_to": leave.request_date_to,
                    "duration_display": leave.duration_display
                    if leave.duration_display
                    else "",
                    "leave_hours": leave.leave_hours,
                    "number_work": leave.number_work,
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
    def get_hr_leave_approval_progress(self, **kwargs):
        """
        API Mobile: Lấy tiến trình phê duyệt của một bản ghi đơn nghỉ phép
        """
        leave_id = kwargs.get("id", 0)
        if not leave_id:
            return {"error": "Thiếu ID đơn nghỉ phép."}
        leave = self.browse(int(leave_id))
        if not leave.exists():
            return {"error": f"Không tìm thấy bản ghi với ID: {leave_id}"}
        approval_steps = []
        for progress in leave.x_approval_progress_ids:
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
    def get_hr_leave_details(self, **kwargs):
        leave_id = kwargs.get("id", 0)
        if not leave_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")
        leave = self.with_context(lang="vi_VN").browse(leave_id)
        if not leave.exists():
            raise UserError(f"Không tìm thấy đơn nghỉ phép với ID: {leave_id}.")
        result = []
        buttons = []
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        if leave.x_approval_btn in (4,):
            buttons.extend(["approval_submit", "set_to_cancel"])
        if leave.x_approval_btn in (1, 2):
            buttons.append("approval_accept")
        if leave.x_approval_btn in (1, 3):
            buttons.append("approval_reject")
        if leave.x_approval_btn in (0, 5):
            buttons.append("approval_set_to_draft")

        result.append(
            {
                "id": leave.id,
                "name": leave.name if leave.name else "",
                "employee_id": leave.employee_id.id,
                "employee_name": leave.employee_id.name
                if leave.employee_id.name
                else "",
                "employee_code": leave.employee_id.employee_code
                if leave.employee_id.employee_code
                else "",
                "division_name": leave.employee_id.division_id.name
                if leave.employee_id.division_id
                else "",
                "department_name": leave.employee_id.department_id.name
                if leave.employee_id.department_id
                else "",
                "group_name": leave.employee_id.group_id.name
                if leave.employee_id.group_id
                else "",
                "job_name": leave.employee_id.job_id.name
                if leave.employee_id.job_id
                else "",
                "holiday_status_id": leave.holiday_status_id.id
                if leave.holiday_status_id
                else 0,
                "holiday_status_name": leave.holiday_status_id.name
                if leave.holiday_status_id
                else "",
                "date_from": self.to_vn_datetime(leave.date_from),
                "date_to": self.to_vn_datetime(leave.date_to),
                "request_date_from": leave.request_date_from,
                "request_date_to": leave.request_date_to,
                "duration_display": leave.duration_display
                if leave.duration_display
                else "",
                "request_unit_half": leave.request_unit_half
                if leave.request_unit_half
                else False,
                "request_date_from_period": leave.request_date_from_period
                if leave.request_date_from_period
                else "",
                "request_unit_hours": leave.request_unit_hours
                if leave.request_unit_hours
                else False,
                "request_hour_from": leave.request_hour_from
                if leave.request_hour_from
                else 0,
                "request_hour_to": leave.request_hour_to
                if leave.request_hour_to
                else 0,
                "leave_hours": leave.leave_hours if leave.leave_hours else 0.0,
                "compensation_work_normal": leave.compensation_work_normal
                if leave.compensation_work_normal
                else 0.0,
                "real_number_work": leave.real_number_work
                if leave.real_number_work
                else 0.0,
                "number_work": leave.number_work,
                "buttons": buttons,
                "state": leave.state if leave.state else "",
                "label_state": selection_dict.get(leave.state, ""),
                "reject_reason": leave.reject_reason if leave.reject_reason else "",
                # "x_approval_btn": leave.x_approval_btn if leave.x_approval_btn else 0,
            }
        )

        return {"records": result}

    @api.model
    def get_create_date_infor(self, **kwargs):
        """
        API trả về thông tin cơ bản về người tạo và ngày tạo của đơn nghỉ phép.
        """
        rec_id = kwargs.get("rec_id")
        if not rec_id:
            return {"error": "Thiếu ID đơn nghỉ phép"}
        leave = self.sudo().browse(int(rec_id))
        if not leave.exists():
            return {"error": "Không tìm thấy đơn nghỉ phép"}
        message = f"Bản ghi được tạo bởi {leave.create_uid.name} vào lúc {self.to_vn_datetime(leave.create_date)}."
        return {
            "id": leave.id,
            "name": leave.display_name,
            "creator_id": leave.create_uid.id,
            "creator_name": leave.create_uid.name,
            "create_date": self.to_vn_datetime(leave.create_date),
            "message": message,
        }

    @api.model
    def create_or_update_hr_leave(self, **kwargs):
        """
        API Mobile: tạo/cập nhật đơn nghỉ phép
        """
        user_id = self._uid
        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id or rec_id == 0:
            if "employee_id" not in vals:
                vals["employee_id"] = employee.id
            rec = self.create(vals)
            # rec.approval_submit()
        else:
            existing = self.browse(rec_id)
            if existing:
                if "id" in vals:
                    vals.pop("id")
                # if existing.state not in ('confirm'):
                #     raise ValidationError("Chỉ có thể cập nhật đơn nghỉ phép ở trạng thái Cần phê duyệt.")
                existing.write(vals)
                rec = existing
            else:
                raise ValidationError(f"Không tồn tại đơn nghỉ phép với ID {rec_id}.")

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def get_holiday_status_id_and_days(self, **kwargs):
        """
        API Mobile:
        Trả danh sách loại nghỉ phép và số ngày/giờ phép còn lại của nhân viên
        với từng loại nghỉ phép, tính theo ngày request (mặc định = hôm nay).
        """
        user_id = self._uid
        request_date_from = kwargs.get("request_date_from")

        request_date = (
            fields.Date.from_string(request_date_from)
            if request_date_from
            else fields.Date.today()
        )

        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        leave_types = self.env["hr.leave.type"].search(
            [("active", "=", True), ("type", "!=", "overtime")]
        )
        Leave = self.env["hr.leave"]
        Allocation = self.env["hr.leave.allocation"]

        result = []

        for lt in leave_types:
            allocations = Allocation.search(
                [
                    ("employee_id", "=", employee.id),
                    ("holiday_status_id", "=", lt.id),
                    ("state", "=", "validate"),
                    "|",
                    ("date_to", "=", False),
                    ("date_to", ">=", request_date),
                    ("date_from", "<=", request_date),
                ]
            )

            allocated_days = sum(a.number_of_days for a in allocations) or 0
            approved_leaves = Leave.search(
                [
                    ("employee_id", "=", employee.id),
                    ("state", "=", "validate"),
                    ("holiday_status_id", "=", lt.id),
                ]
            )
            used_days = sum(l.number_of_days for l in approved_leaves) or 0
            days_remaining = allocated_days - used_days
            if days_remaining < 0:
                days_remaining = 0

            result.append(
                {
                    "holiday_status_id": lt.id,
                    "holiday_status_name": lt.name,
                    "code": lt.x_leave_type_code,
                    "days_remaining": days_remaining,
                }
            )

        return {"records": result}

    @api.model
    def get_holiday_details_by_type(self):
        """
        API Mobile: Trả về chi tiết ngày/giờ nghỉ theo mã loại phép (P, NB, KL,...)
        """
        user_id = self._uid
        request_date = fields.Date.today()

        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not employee:
            return {"error": "Không tìm thấy nhân viên."}

        # Lấy toàn bộ loại phép đang hoạt động
        leave_types = self.env["hr.leave.type"].search([])

        # Sử dụng hàm build-in của Odoo để lấy dữ liệu phân bổ (allocations)
        # Hàm này trả về chi tiết số ngày đã dùng, tổng số ngày... của nhân viên
        leave_data = leave_types.get_allocation_data(employee, request_date)
        result = []
        employee_data_list = leave_data.get(employee, [])
        data_map = {d[3]: d[1] for d in employee_data_list}

        for lt in leave_types:
            lt_id = lt.id
            lt_code = lt.x_leave_type_code
            if lt_code not in ("P", "NB"):
                continue
            stats = data_map.get(lt_id, {})

            total_allocated = stats.get("max_leaves", 0)
            leaves_taken = stats.get("leaves_taken", 0)
            remaining = stats.get("remaining_leaves", 0)
            res_item = {
                "holiday_status_id": lt_id,
                "holiday_status_name": lt.name,
                "code": lt_code,
            }
            if lt_code == "P":
                res_item.update(
                    {
                        "total_allocated": total_allocated,
                        "used_days": leaves_taken,
                        "remaining_days": remaining,
                        "unit": "days",
                    }
                )
            elif lt_code == "NB":
                res_item.update(
                    {
                        "used_hours": leaves_taken,
                        "remaining_hours": remaining,
                        "unit": "hours",
                    }
                )

            result.append(res_item)

        other_leaves = self.env["hr.leave"].search(
            [
                ("employee_id", "=", employee.id),
                ("state", "=", "validate"),
                ("holiday_status_id.x_leave_type_code", "not in", ("P", "NB", "OT")),
                ("date_from", "<=", fields.Datetime.now()),
            ]
        )
        kl_leaves = other_leaves.filtered(
            lambda x: x.holiday_status_id.x_leave_type_code == "KL"
        )
        total_kl_hours = sum(kl_leaves.mapped("number_of_hours"))
        remaining_others = other_leaves.filtered(
            lambda x: x.holiday_status_id.x_leave_type_code != "KL"
        )
        total_other_days = sum(remaining_others.mapped("number_of_days"))
        result.append(
            {
                "holiday_status_name": "Nghỉ không lương",
                "code": "KL",
                "used_hours": total_kl_hours,
                "unit": "hours",
            }
        )
        result.append(
            {
                "holiday_status_name": "Các loại nghỉ khác (Cưới, Ma chay...)",
                "code": "OTHER",
                "used_days": total_other_days,
                "unit": "days",
            }
        )

        return {"records": result}

    @api.model
    def app_approval_submit(self, **kwargs):
        """
        API Mobile: Trình duyệt đơn nghỉ phép
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")

        leave = self.sudo().browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại đơn nghỉ phép với ID {rec_id}.")
        if leave.state != "confirm":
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
        API Mobile: Duyệt đơn nghỉ phép
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")

        leave = self.browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại đơn nghỉ phép với ID {rec_id}.")
        if leave.state != "validate1":
            raise ValidationError("Không thể duyệt đơn này.")
        leave.approval_accept()
        self.env.invalidate_all()

        return {
            "id": leave.id,
            "state": leave.state,
            "name": leave.name,
        }

    @api.model
    def app_approval_reject(self, **kwargs):
        """
        API Mobile: Từ chối đơn nghỉ phép
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")
        leave = self.sudo().browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại đơn nghỉ phép với ID {rec_id}.")
        leave.sudo().approval_reject()
        self.env.invalidate_all()

        return {
            "id": leave.id,
            "state": leave.state,
            "name": leave.name,
        }

    @api.model
    def app_approval_set_to_draft(self, **kwargs):
        """
        API Mobile: Từ chối đơn nghỉ phép
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")
        leave = self.sudo().browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại đơn nghỉ phép với ID {rec_id}.")
        leave.sudo().approval_set_to_draft()
        self.env.invalidate_all()

        return {
            "id": leave.id,
            "state": leave.state,
            "name": leave.name,
        }

    @api.model
    def app_approval_set_to_cancel(self, **kwargs):
        """
        API Mobile: Hủy đơn nghỉ phép
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")
        leave = self.sudo().browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại đơn nghỉ phép với ID {rec_id}.")
        leave.sudo().set_to_cancel()
        self.env.invalidate_all()

        return {
            "id": leave.id,
            "state": leave.state,
            "name": leave.name,
        }

    @api.model
    def app_delete_hr_leave(self, **kwargs):
        leave_id = kwargs.get("id", 0)
        if not leave_id:
            raise ValidationError("Thiếu ID đơn nghỉ phép.")
        leave = self.browse(leave_id)
        if not leave.exists():
            raise UserError(f"Không tìm thấy đơn nghỉ phép với ID: {leave_id}.")
        try:
            leave.unlink()
            # self.env.invalidate_all()
        except Exception as e:
            raise ValidationError(f"Không thể xóa đơn nghỉ phép. Lỗi: {str(e)}") from e

        return {"status": "success", "message": "Xóa đơn nghỉ phép thành công."}

    @api.model
    def create_or_update_overtime_register(self, **kwargs):
        """
        API Mobile: tạo/cập nhật đề xuất tăng ca
        """
        user_id = self._uid
        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        vals = kwargs.copy()
        vals["type"] = "overtime"
        rec_id = vals.get("id")
        if "coefficient" in vals:
            vals["app_coefficient"] = vals["coefficient"]
        if not rec_id or rec_id == 0:
            if "employee_id" not in vals:
                vals["employee_id"] = employee.id
            rec = self.create(vals)
            # rec.approval_submit()
        else:
            existing = self.browse(rec_id)
            if existing:
                if "id" in vals:
                    vals.pop("id")

                existing.write(vals)
                rec = existing
            else:
                raise ValidationError(f"Không tồn tại đề xuất tăng ca với ID {rec_id}.")

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def get_overtime_holiday_status_id(self):
        """
        API Mobile:
        Trả danh sách loại tăng ca
        """
        user_id = self._uid
        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )
        leave_types = self.env["hr.leave.type"].search(
            [("active", "=", True), ("type", "=", "overtime")]
        )
        result = []
        for lt in leave_types:
            result.append(
                {
                    "holiday_status_id": lt.id,
                    "holiday_status_name": lt.name,
                    "code": lt.x_leave_type_code,
                }
            )
        return {"records": result}

    @api.model
    def app_delete_overtime_register(self, **kwargs):
        leave_id = kwargs.get("id", 0)
        if not leave_id:
            raise ValidationError("Thiếu ID đề xuất tăng ca.")
        leave = self.browse(leave_id)
        if not leave.exists():
            raise UserError(f"Không tìm thấy đề xuất tăng ca với ID: {leave_id}.")
        try:
            if leave.state == "confirm":
                raise ValidationError(
                    "Chỉ có thể xóa đề xuất tăng ca ở trạng thái Cần phê duyệt."
                )
            leave.unlink()
            # self.env.invalidate_all()
        except Exception as e:
            raise ValidationError(
                f"Không thể xóa đề xuất tăng ca. Lỗi: {str(e)}"
            ) from e

        return {"status": "success", "message": "Xóa đề xuất tăng ca thành công."}

    @api.model
    def get_list_overtime_register(self, **kwargs):
        """
        API mobile gọi để lấy danh sách đề xuất tăng ca
        """
        user_id = self._uid
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        state = kwargs.get("state")
        approve_hr_leave = kwargs.get("approve_hr_leave", False)
        domain = [("type", "=", "overtime")]
        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        filter_employee_id = kwargs.get("employee_id")
        if not approve_hr_leave:
            domain.append(("employee_id", "=", employee.id))
        else:
            visible_employee_ids = (
                self.env["hr.employee"].search([("id", "!=", employee.id)]).ids
            )
            domain.append(("employee_id", "in", visible_employee_ids))
            if filter_employee_id:
                domain.append(("employee_id", "=", int(filter_employee_id)))
        if date_from:
            domain.append(("request_date_from", ">=", date_from))
        if date_to:
            domain.append(("request_date_from", "<=", date_to))
        if state:
            domain.append(("state", "=", state))
        need_approval = kwargs.get("need_approval", False)
        if need_approval:
            domain.append(("x_current_approver_ids", "in", [user_id]))

        leaves = self.search(
            domain, offset=offset, limit=limit, order="request_date_from desc, id desc"
        )
        total_count = self.search_count(domain)
        result = []
        for leave in leaves.sudo():
            next_step_data = {}
            current_progress = leave.x_approval_progress_ids.filtered(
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
                    "id": leave.id,
                    "name": leave.name if leave.name else "",
                    "employee_id": leave.employee_id.id,
                    "employee_name": leave.employee_id.name,
                    "employee_code": leave.employee_id.employee_code,
                    "state": leave.state if leave.state else "",
                    # "label_state": selection_dict.get(leave.state, ''),
                    "holiday_status_id": leave.holiday_status_id.id
                    if leave.holiday_status_id
                    else 0,
                    "holiday_status_name": leave.holiday_status_id.name
                    if leave.holiday_status_id
                    else "",
                    "date_from": self.to_vn_datetime(leave.date_from),
                    "date_to": self.to_vn_datetime(leave.date_to),
                    "request_date_from": leave.request_date_from,
                    "request_date_to": leave.request_date_to,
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
    def get_overtime_register_details(self, **kwargs):
        leave_id = kwargs.get("id", 0)
        if not leave_id:
            raise ValidationError("Thiếu ID đề xuất tăng ca.")
        leave = self.with_context(lang="vi_VN").browse(leave_id)
        if not leave.exists():
            raise UserError(f"Không tìm thấy đề xuất tăng ca với ID: {leave_id}.")
        result = []
        buttons = []
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_day_type = self.fields_get(["day_type"])["day_type"]
        day_type_dict = dict(field_day_type["selection"])
        field_allocation = self.fields_get(["allocation"])["allocation"]
        allocation_dict = dict(field_allocation["selection"])
        field_overtime_type = self.fields_get(["overtime_type"])["overtime_type"]
        overtime_type_dict = dict(field_overtime_type["selection"])
        if leave.x_approval_btn in (4,):
            buttons.extend(["approval_submit", "set_to_cancel"])
        if leave.x_approval_btn in (1, 2):
            buttons.append("approval_accept")
        if leave.x_approval_btn in (1, 3):
            buttons.append("approval_reject")
        if leave.x_approval_btn in (0, 5):
            buttons.append("approval_set_to_draft")

        attachments = leave.att_file
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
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
                }
            )

        result.append(
            {
                "id": leave.id,
                "name": leave.name if leave.name else "",
                "employee_id": leave.employee_id.id,
                "employee_name": leave.employee_id.name
                if leave.employee_id.name
                else "",
                "employee_code": leave.employee_id.employee_code
                if leave.employee_id.employee_code
                else "",
                "division_name": leave.employee_id.division_id.name
                if leave.employee_id.division_id
                else "",
                "department_name": leave.employee_id.department_id.name
                if leave.employee_id.department_id
                else "",
                "group_name": leave.employee_id.group_id.name
                if leave.employee_id.group_id
                else "",
                "job_name": leave.employee_id.job_id.name
                if leave.employee_id.job_id
                else "",
                "holiday_status_id": leave.holiday_status_id.id
                if leave.holiday_status_id
                else 0,
                "holiday_status_name": leave.holiday_status_id.name
                if leave.holiday_status_id
                else "",
                "overtime_type": leave.overtime_type if leave.overtime_type else "",
                "label_overtime_type": overtime_type_dict.get(leave.overtime_type, ""),
                "resource_calendar_id": leave.resource_calendar_id.id
                if leave.resource_calendar_id
                else 0,
                "resource_calendar_name": leave.resource_calendar_id.name
                if leave.resource_calendar_id
                else "",
                "date_from": self.to_vn_datetime(leave.date_from),
                "date_to": self.to_vn_datetime(leave.date_to),
                "request_date_from": leave.request_date_from,
                "request_date_to": leave.request_date_to,
                "duration_display": leave.duration_display
                if leave.duration_display
                else "",
                "request_unit_half": leave.request_unit_half
                if leave.request_unit_half
                else False,
                "request_date_from_period": leave.request_date_from_period
                if leave.request_date_from_period
                else "",
                "request_unit_hours": leave.request_unit_hours
                if leave.request_unit_hours
                else False,
                "request_hour_from": leave.request_hour_from
                if leave.request_hour_from
                else 0,
                "request_hour_to": leave.request_hour_to
                if leave.request_hour_to
                else 0,
                "day_type": leave.day_type if leave.day_type else "",
                "label_day_type": day_type_dict.get(leave.day_type, ""),
                "allocation": leave.allocation if leave.allocation else "",
                "label_allocation": allocation_dict.get(leave.allocation, ""),
                "coefficient": leave.coefficient,
                "number_minutes": leave.number_minutes,
                "hours_of_break": leave.hours_of_break,
                "hours_overtime": leave.hours_overtime if leave.hours_overtime else 0.0,
                "buttons": buttons,
                "state": leave.state if leave.state else "",
                "label_state": selection_dict.get(leave.state, ""),
                "reject_reason": leave.reject_reason if leave.reject_reason else "",
                "result_files": result_files,
                # "x_approval_btn": leave.x_approval_btn if leave.x_approval_btn else 0,
            }
        )
        return {"records": result}

    @api.model
    def attach_files(self, record_id, file_data_list):
        if not record_id or not file_data_list:
            return []
        record = self.browse(record_id)
        if not record.exists():
            raise UserError(
                f"Không tìm thấy bản ghi đề xuất tăng ca với ID: {record_id}."
            )
        if record.state not in ("confirm", "validate1"):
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
            current_attachments = record.att_file.ids
            record.write(
                {"att_file": [(6, 0, current_attachments + new_attachment_ids)]}
            )
        return new_attachment_ids

    @api.model
    def delete_att_file(self, **kwargs):
        record_id = kwargs.get("id")
        attachment_id = kwargs.get("attachment_id")
        if not record_id or not attachment_id:
            return {"success": False, "message": "Thiếu record_id hoặc attachment_id"}
        record = self.browse(record_id)

        if not record.exists():
            return {
                "success": False,
                "message": f"Không tìm thấy đề xuất tăng ca ID {record_id}",
            }
        if record.state != "waiting":
            return {
                "success": False,
                "message": "Chỉ được phép xóa file khi phiếu đang ở trạng thái 'Chờ duyệt'.",
            }
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}

        if attachment.id not in record.evidence_attachment.ids:
            return {
                "success": False,
                "message": "File không thuộc phiếu đề xuất tăng ca này. Không thể xóa.",
            }
        try:
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa file ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}

    @api.constrains("date_from", "date_to", "employee_id")
    def _check_date_state(self):
        if self.env.context.get("leave_skip_state_check"):
            return
        for holiday in self:
            if holiday.state == "validate1":
                continue
            if holiday.state in ["validate"]:
                raise ValidationError(
                    _("Sửa đổi này không được phép ở trạng thái hiện tại.")
                )
