from odoo import models, fields, api


import math
import pytz


def calculate_distance(lat1, lon1, lat2, lon2):
    """Tính khoảng cách giữa 2 điểm (mét) bằng công thức Haversine"""
    R = 6371000  # Bán kính trái đất tính bằng mét
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_google_maps_url(latitude, longitude):
    return f"https://maps.google.com?q={latitude},{longitude}"


class DriverAttendance(models.Model):
    _name = "driver.attendance"
    _description = "Chấm công lái xe"
    _inherit = "mail.thread"

    employee_id = fields.Many2one("hr.employee", string="Nhân viên", required=True)
    employee_code = fields.Char(
        string="Mã nhân viên", related="employee_id.employee_code", store=True
    )
    job_id = fields.Many2one(
        string="Chức danh", related="employee_id.job_id", store=False
    )
    attendance_date = fields.Date(string="Ngày chấm công", required=True)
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
        compute="compute_dayofweek",
        store=True,
        readonly=True,
    )
    route_allowance_id = fields.Many2one(
        "hr.route.allowance", string="Tuyến đường", required=False
    )
    allowance_amount = fields.Monetary(
        string="Phụ cấp tuyến", currency_field="currency_id"
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Tiền tệ",
        default=lambda self: self.env.company.currency_id,
    )
    distance = fields.Float(string="Số Km", help="Khoảng cách di chuyển trong ngày")
    work_day_count = fields.Float(string="Công quy đổi")
    in_latitude = fields.Float(
        string="Vĩ độ vào",
        digits=(10, 7),
        readonly=False,
        aggregator=None,
        tracking=True,
    )
    in_longitude = fields.Float(
        string="Kinh độ vào",
        digits=(10, 7),
        readonly=False,
        aggregator=None,
        tracking=True,
    )
    out_latitude = fields.Float(
        string="Vĩ độ ra",
        digits=(10, 7),
        readonly=False,
        aggregator=None,
        tracking=True,
    )
    out_longitude = fields.Float(
        string="Kinh độ ra",
        digits=(10, 7),
        readonly=False,
        aggregator=None,
        tracking=True,
    )
    check_in = fields.Datetime(string="Giờ vào ca", tracking=True)
    check_out = fields.Datetime(string="Giờ ra", tracking=True)
    group_ids = fields.Many2many(
        "sv.employee.group",
        "driver_attendance_group_rel",
        "driver_attendance_id",
        "group_id",
        readonly=True,
        string="Nhóm/ Chi nhánh",
    )
    log_ids = fields.One2many(
        "driver.attendance.log", "driver_attendance_id", string="Lịch sử chi tiết"
    )

    def action_calculate_vietmap_distance(self):
        """
        Gọi API Vietmap Matrix để lấy khoảng cách thực tế giữa điểm vào và điểm ra.
        Đơn vị trả về: Kilomet (km).
        """
        import requests
        import logging

        _logger = logging.getLogger(__name__)

        # 1. Lấy API Key từ System Parameters
        api_key = self.env["ir.config_parameter"].sudo().get_param("viet_map_api_key")
        for rec in self:
            if not (
                rec.in_latitude
                and rec.in_longitude
                and rec.out_latitude
                and rec.out_longitude
            ):
                continue
            if not api_key:
                _logger.warning(
                    "Chưa cấu hình viet_map_api_key trong System Parameters!"
                )
                continue
            # 2. Cấu hình tham số gọi Vietmap (Matrix API)
            url = "https://maps.vietmap.vn/api/matrix"
            params = [
                ("apikey", api_key),
                ("point", f"{rec.in_latitude},{rec.in_longitude}"),
                ("point", f"{rec.out_latitude},{rec.out_longitude}"),
                ("vehicle", "motorcycle"),
            ]
            try:
                response = requests.get(url, params=params, timeout=5)
                res_data = response.json()
                if res_data.get("code") == "OK" and res_data.get("distances"):
                    distance_meter = res_data["distances"][0][1]

                    # Đổi sang km và gán vào field distance
                    rec.distance = round(distance_meter / 1000, 2)
                else:
                    _logger.error("Vietmap Matrix Error: %s", res_data.get("messages"))
            except Exception as e:
                _logger.error("Không thể kết nối API Vietmap: %s", str(e))

    @api.onchange("route_allowance_id")
    def onchange_route_allowance_id(self):
        for rec in self:
            if rec.route_allowance_id:
                rec.allowance_amount = rec.route_allowance_id.allowance_amount
            else:
                rec.allowance_amount = 0.0

    @api.depends("attendance_date")
    def compute_dayofweek(self):
        for rec in self:
            rec.dayofweek = False
            if not rec.attendance_date:
                continue
            rec.dayofweek = str(rec.attendance_date.weekday())

    def action_in_attendance_maps(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": get_google_maps_url(self.in_latitude, self.in_longitude),
            "target": "new",
        }

    def action_out_attendance_maps(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": get_google_maps_url(self.out_latitude, self.out_longitude),
            "target": "new",
        }

    @api.model
    def create_attendance_gps(self, **kwargs):
        """Tạo chấm công gps từ dữ liệu gửi lên từ mobile app và lưu log chi tiết"""
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        now_utc = fields.Datetime.now()
        now_vn = fields.Datetime.context_timestamp(self, now_utc)
        today = now_vn.date()
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            return {
                "status": "error",
                "message": "Không tìm thấy nhân viên liên kết với tài khoản này.",
            }
        if employee.job_id and not employee.job_id.allow_gps_attendance:
            return {
                "status": "error",
                "message": "Chức danh của bạn không được phép chấm công bằng GPS.",
            }
        lat = float(kwargs.get("latitude", 0.0))
        lng = float(kwargs.get("longitude", 0.0))
        reason = kwargs.get("reason", "")
        address = kwargs.get("address", "")
        address_name = kwargs.get("address_name", "")
        address_detail = kwargs.get("address_detail", "")
        is_driver = (
            employee.job_id.position_code == "NV14" if employee.job_id else False
        )
        # all_groups = self.env['sv.employee.group'].sudo().search([
        #     ('latitude', '!=', 0),
        #     ('longitude', '!=', 0)
        # ])
        # matched_group_id = False
        # for group in all_groups:
        #     dist = calculate_distance(lat, lng, group.latitude, group.longitude)
        #     if dist <= getattr(group, 'distance_tolerance', 1000.0):
        #         matched_group_id = group.id
        #         break
        # if not matched_group_id:
        #     return {
        #         'status': 'error',
        #         'message': 'Bạn đang nằm ngoài phạm vi cho phép của các chi nhánh. Vui lòng kiểm tra lại vị trí.'
        #     }
        action_type = "update"
        res_id = False
        try:
            if is_driver:
                att_today = self.sudo().search(
                    [
                        ("employee_id", "=", employee.id),
                        ("attendance_date", "=", today),
                    ],
                    limit=1,
                    order="id desc",
                )
                # existing_groups = att_today.group_ids.ids if att_today else []
                # new_group_list = list(set(existing_groups + [matched_group_id]))
                # group_command = [(6, 0, new_group_list)]
                if not att_today:
                    # Tạo mới hoàn toàn
                    att_today = self.sudo().create(
                        {
                            "employee_id": employee.id,
                            "check_in": now_utc,
                            "attendance_date": today,
                            "in_latitude": lat,
                            "in_longitude": lng,
                            # 'group_ids': group_command,
                        }
                    )
                    action_type = "check_in"
                    res_id = att_today.id
                else:
                    # Kiểm tra giờ vào theo múi giờ VN
                    check_in_vn = (
                        pytz.utc.localize(att_today.check_in).astimezone(tz)
                        if att_today.check_in
                        else False
                    )
                    is_check_in_empty = (
                        not check_in_vn
                        or check_in_vn.strftime("%H:%M:%S") == "00:00:00"
                    )
                    if is_check_in_empty:
                        att_today.sudo().write(
                            {
                                "check_in": now_utc,
                                "in_latitude": lat,
                                "in_longitude": lng,
                                # 'group_ids': group_command,
                            }
                        )
                        action_type = "check_in"
                    else:
                        att_today.sudo().write(
                            {
                                "check_out": now_utc,
                                "out_latitude": lat,
                                "out_longitude": lng,
                                # 'group_ids': group_command,
                            }
                        )
                        action_type = "check_out"
                    res_id = att_today.id

            else:
                # --- LUỒNG 2: CHẤM CÔNG NHÂN VIÊN KHÁC (hr.attendance) ---
                att_today = (
                    self.env["hr.attendance"]
                    .sudo()
                    .search(
                        [
                            ("employee_id", "=", employee.id),
                            ("attendance_date", "=", today),
                        ],
                        limit=1,
                        order="attendance_date desc",
                    )
                )
                if not att_today:
                    att_today = (
                        self.env["hr.attendance"]
                        .sudo()
                        .create(
                            {
                                "employee_id": employee.id,
                                "in_mode": "kiosk",
                                "check_in": now_utc,
                                "in_latitude": lat,
                                "in_longitude": lng,
                            }
                        )
                    )
                    action_type = "check_in"
                    res_id = att_today.id
                else:
                    is_check_in_empty = (
                        not att_today.check_in or att_today.check_in_time == "00:00:00"
                    )
                    if is_check_in_empty:
                        att_today.sudo().write(
                            {
                                "check_in": now_utc,
                                "in_mode": "kiosk",
                                "in_latitude": lat,
                                "in_longitude": lng,
                            }
                        )
                        action_type = "update"
                    else:
                        att_today.sudo().write(
                            {
                                "check_out": now_utc,
                                "out_mode": "kiosk",
                                "out_latitude": lat,
                                "out_longitude": lng,
                            }
                        )
                        action_type = "check_out"
                    res_id = att_today.id
                self.env["zk.machine.attendance"].sudo().create(
                    {
                        "employee_id": employee.id,
                        "punching_time": now_utc,
                        "punch_type": "0",  # Check In
                        "attendance_type": "0",  # Finger
                    }
                )

            # lưu log
            log = (
                self.env["driver.attendance.log"]
                .sudo()
                .create(
                    {
                        "driver_attendance_id": res_id if is_driver else False,
                        "hr_attendance_id": res_id if not is_driver else False,
                        "attendance_time": now_utc,
                        "latitude": lat,
                        "longitude": lng,
                        "reason": reason,
                        "address": address,
                        "address_name": address_name,
                        "address_detail": address_detail,
                        "action_type": action_type,
                        # 'employee_id': employee.id
                    }
                )
            )
            detail_id = log.id if log else 0
            return {
                "status": "success",
                "type": action_type,
                "id": detail_id,
                "res_id": res_id,
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
