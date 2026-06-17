from odoo import fields, models


class ProbationaryManagementLine(models.Model):
    _name = "challenge.employee.line"
    _description = "Kế hoạch thử việc"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    challenge_employee_id = fields.Many2one(
        "challenge.employee", "Đánh giá thử việc QLCN khối kinh doanh"
    )
    display_type = fields.Selection(
        [
            ("line", "Dòng"),
            ("line_section", "Section"),
            ("line_note", "Note"),
        ],
        string="Loại hiển thị",
        default="line",
    )
    sequence = fields.Integer(string="TT", default=10)
    stt = fields.Char("STT")
    name = fields.Char("Mục tiêu cụ thể")
    result = fields.Char("Kết quả đầu ra")
    start_date = fields.Date("Thời gian bắt đầu")
    end_date = fields.Date("Thời gian kết thúc")
    percentage = fields.Integer("Tỷ trọng")
    measurement = fields.Char("Phương pháp đo lường")
    description = fields.Char("Mô tả kết quả thực hiện")
    self_review = fields.Integer("Cá nhân tự đánh giá (%)")
    mentor_review = fields.Integer("Quản lý đánh giá (%)")
