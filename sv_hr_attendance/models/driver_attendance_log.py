from odoo import models, fields, api
import pytz
from datetime import datetime
import requests


def get_google_maps_url(latitude, longitude):
    return f"https://maps.google.com?q={latitude},{longitude}"


class DriverAttendanceLog(models.Model):
    _name = "driver.attendance.log"
    _description = "Lịch sử chấm công gps cho cả lái xe và nhân viên"
    _order = "attendance_time desc"
    _inherit = "mail.thread"

    driver_attendance_id = fields.Many2one(
        "driver.attendance", string="Bản ghi gốc", ondelete="cascade"
    )
    hr_attendance_id = fields.Many2one(
        "hr.attendance", string="Bản ghi chấm công HR", ondelete="cascade"
    )
    employee_id = fields.Many2one(
        "hr.employee", string="Nhân viên", compute="compute_employee_id", store=True
    )
    attendance_time = fields.Datetime(
        string="Giờ chấm công", default=fields.Datetime.now
    )
    group_id = fields.Many2one("sv.employee.group", string="Chi nhánh")
    address = fields.Char(string="Địa chỉ", store=True)
    reason = fields.Char(string="Lý do", help="Lý do cập nhật chấm công (nếu có)")
    address_name = fields.Char(
        string="Tên địa điểm", help="Tên địa điểm chấm công (nếu có)"
    )
    address_detail = fields.Char(
        string="Chi tiết địa chỉ", help="Chi tiết địa chỉ chấm công (nếu có)"
    )
    latitude = fields.Float(string="Vĩ độ", digits=(10, 7))
    longitude = fields.Float(string="Kinh độ", digits=(10, 7))
    action_type = fields.Selection(
        [("check_in", "Giờ vào"), ("check_out", "Giờ ra"), ("update", "Cập nhật")],
        string="Loại thao tác",
    )
    attachment_ids = fields.Many2many("ir.attachment", string="Ảnh đính kèm")

    @api.depends(
        "driver_attendance_id",
        "hr_attendance_id",
        "driver_attendance_id.employee_id",
        "hr_attendance_id.employee_id",
    )
    def compute_employee_id(self):
        for record in self:
            record.employee_id = (
                record.driver_attendance_id.employee_id
                if record.driver_attendance_id
                else record.hr_attendance_id.employee_id
            )

    def _get_vietmap_address(self, lat=None, lng=None):
        """Hàm helper lấy địa chỉ từ Vietmap"""
        api_key = self.env["ir.config_parameter"].sudo().get_param("viet_map_api_key")
        if not api_key or not lat or not lng:
            return False
        url = "https://maps.vietmap.vn/api/reverse/v4"
        params = {"apikey": api_key, "lat": lat, "lng": lng, "display_type": 4}
        try:
            response = requests.get(url, params=params, timeout=5)
            data = response.json()
            if data and isinstance(data, list) and len(data) > 0:
                # Vietmap trả về một list, lấy phần tử đầu tiên
                return data[0].get("display")
        except Exception as e:
            import logging

            _logger = logging.getLogger(__name__)
            _logger.error("Vietmap API Error: %s", str(e))
        return False

    def get_vietmap_address(self):
        address = self._get_vietmap_address(self.latitude, self.longitude)
        self.address = address

    @api.model
    def app_get_address_from_coords(self, **kwargs):
        """
        API Mobile: Lấy địa chỉ từ tọa độ (Reverse Geocoding) qua Vietmap
        Input: latitude, longitude
        """
        lat = kwargs.get("latitude")
        lng = kwargs.get("longitude")

        if not lat or not lng:
            return {
                "status": "error",
                "address": "",
                "message": "Thiếu tọa độ latitude hoặc longitude.",
            }
        # Gọi hàm helper đã có sẵn của bạn để lấy địa chỉ từ Vietmap
        address = self.sudo()._get_vietmap_address(lat=lat, lng=lng)
        if address:
            return {
                "status": "success",
                "address": address,
                "latitude": lat,
                "longitude": lng,
            }

        return {
            "status": "error",
            "address": "",
            "message": "Không thể lấy được địa chỉ từ Vietmap hoặc API Key hết hạn.",
        }

    # @api.model_create_multi
    # def create(self, vals_list):
    #     for vals in vals_list:
    #         lat = vals.get('latitude')
    #         lng = vals.get('longitude')
    #         if lat and lng and not vals.get('adress'):
    #             address = self._get_vietmap_address(lat, lng)
    #             if address:
    #                 vals['address'] = address
    #     return super().create(vals_list)

    @api.model
    def get_list_driver_attendance_log(self, **kwargs):
        """
        API mobile lấy danh sách lịch sử log chi tiết của nhân viên.
        """
        user_id = self._uid
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            return {"total": 0, "records": [], "message": "Không tìm thấy nhân viên."}
        domain = [("employee_id", "=", employee.id)]
        if date_from:
            dt_from = datetime.strptime(date_from + " 00:00:00", "%Y-%m-%d %H:%M:%S")
            dt_from_utc = tz.localize(dt_from).astimezone(pytz.utc)
            domain.append(
                ("attendance_time", ">=", fields.Datetime.to_string(dt_from_utc))
            )
        if date_to:
            dt_to = datetime.strptime(date_to + " 23:59:59", "%Y-%m-%d %H:%M:%S")
            # 2. Gán múi giờ VN và chuyển về UTC
            dt_to_utc = tz.localize(dt_to).astimezone(pytz.utc)
            domain.append(
                ("attendance_time", "<=", fields.Datetime.to_string(dt_to_utc))
            )
        logs = (
            self.env["driver.attendance.log"]
            .sudo()
            .search(domain, offset=offset, limit=limit, order="attendance_time desc")
        )
        total_count = self.env["driver.attendance.log"].sudo().search_count(domain)
        result = []
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        for log in logs:
            result_files = []
            for att in log.attachment_ids:
                # Đảm bảo file ở chế độ công khai để mobile có thể hiển thị
                if not att.public:
                    att.sudo().write({"public": True})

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
                    "attendance_time": fields.Datetime.to_string(log.attendance_time),
                    # "group_id": log.group_id.id,
                    # "group_name": log.group_id.name or '',
                    "address": log.address or "",
                    "reason": log.reason or "",
                    "address_name": log.address_name or "",
                    "address_detail": log.address_detail or "",
                    "latitude": log.latitude,
                    "longitude": log.longitude,
                    "action_type": log.action_type,
                    "files": result_files,
                }
            )
        return {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result,
        }

    def action_attendance_maps(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": get_google_maps_url(self.latitude, self.longitude),
            "target": "new",
        }

    def open_full_log_form(self):
        return {
            "name": "Chi tiết lịch sử chấm công",
            "type": "ir.actions.act_window",
            "res_model": "driver.attendance.log",
            "res_id": self.id,
            "view_mode": "form",
            "target": "current",
        }

    @api.model
    def upload_attendance_image(self, log_id, file_data_list):
        """
        API mobile gọi để upload ảnh đính kèm vào log chấm công.
        log_id: ID của bản ghi driver.attendance.log vừa tạo/cập nhật.
        file_data_list: Danh sách chứa dictionary file dữ liệu [{'name': '...', 'datas': 'base64_string'}]
        """
        if not log_id or not file_data_list:
            return {"status": "error", "message": "Thiếu dữ liệu log hoặc file."}
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            return {
                "status": "error",
                "message": "Không tìm thấy nhân viên liên kết với tài khoản này.",
            }
        log_record = self.sudo().browse(log_id)
        if not log_record.exists():
            return {
                "status": "error",
                "message": f"Không tìm thấy bản ghi log với ID: {log_id}.",
            }
        attachments = []
        try:
            for file_data in file_data_list:
                base64_data = file_data.get("datas")
                file_name = file_data.get("name", "attendance_photo.jpg")
                if base64_data:
                    attachment = (
                        self.env["ir.attachment"]
                        .sudo()
                        .create(
                            {
                                "name": file_name,
                                "type": "binary",
                                "datas": base64_data,
                                "res_model": "driver.attendance.log",
                                "res_id": log_id,
                                "public": True,
                                "mimetype": "image/jpeg",
                            }
                        )
                    )
                    attachments.append(attachment.id)
            if attachments:
                log_record.write(
                    {"attachment_ids": [(4, att_id) for att_id in attachments]}
                )
                return {"status": "success", "message": "Upload ảnh thành công."}
            return {"status": "error", "message": "Không có dữ liệu ảnh hợp lệ."}
        except Exception as exc:
            return {"status": "error", "message": f"Lỗi upload: {str(exc)}"}
