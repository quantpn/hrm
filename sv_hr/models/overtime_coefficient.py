from odoo import fields, models


class OvertimeCoefficient(models.Model):
    _name = "overtime.coefficient"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Hệ số tăng ca từng khu vực"

    area_id = fields.Many2one("area.category", "Danh mục khu vực", required=True)
    overtime_type = fields.Selection(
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
        string="Loại tăng ca",
        required=True,
        default="overtime",
    )
    # overtime_type = fields.Selection([('collaborate', 'Công tác'), ('opening', 'Khai trương'), ('promotion', 'Triển khai CTKM'), ('inventory', 'Kiểm kê'),
    #                                   ('movement', 'Ghi nhận công di chuyển'), ('overtime', 'Tăng ca làm việc')], string="Loại tăng ca", default='overtime', required=True)
    day_type = fields.Selection(
        [
            ("normal", "Ngày thường"),
            ("week_off", "Ngày nghỉ tuần"),
            ("holiday", "Ngày nghỉ lễ"),
        ],
        string="Loại ngày",
        default="normal",
        required=True,
    )
    coefficient = fields.Float("Hệ số tăng ca", default=1.0, required=True)
    payment_method = fields.Selection(
        [
            ("salary", "Thanh toán lương"),
            ("leave", "Cộng quỹ nghỉ bù"),
            ("other", "Khác"),
            ("attendance", "Tính vào công"),
        ],
        string="Hình thức thanh toán",
        default="salary",
        required=True,
    )
    number_minutes = fields.Float("Số phút tăng ca tối thiểu", default=60)
    salary_overtime = fields.Text("Mức lương tính làm thêm giờ")
    plan = fields.Text("Phương án")
    note = fields.Text("Ghi chú")
    condition = fields.Text("Điều kiện")
