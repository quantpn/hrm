from odoo import fields, models
from odoo.exceptions import ValidationError
import math


class PullAllAttendance(models.TransientModel):
    _name = "pull.all.attendance"
    _description = "Kéo lại công"

    start_date = fields.Date(string="Từ ngày", required=True)
    end_date = fields.Date(string="Đến ngày", required=True)

    def action_pull_attendance(self):
        """Khi nhấn nút 'Kéo toàn bộ dữ liệu chấm công'"""
        self.ensure_one()
        start_date = self.start_date
        end_date = self.end_date
        if not start_date or not end_date:
            raise ValidationError("Vui lòng chọn khoảng thời gian cần kéo công!")

        # Tính toán batch
        Device = self.env["biometric.device.details"]
        total_devices = Device.search_count([])
        batch_size = 1
        total_batches = math.ceil(total_devices / batch_size)

        for batch_index in range(total_batches):
            # Tạo queue job cho từng batch
            Device.with_delay(
                priority=10, max_retries=1
            ).job_run_download_batch_by_date(
                batch_index, batch_size, start_date, end_date
            )

        Device.with_delay(
            priority=12, max_retries=1
        ).cron_queue_sync_attendance_by_date(start_date, end_date)

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Đang khởi tạo các job kéo công!",
                "message": f"Đã tạo {total_batches} batch job để kéo công từ {start_date} đến {end_date}.",
                "type": "success",
                "sticky": False,
            },
        }
