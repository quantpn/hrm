from odoo import fields, models


class InsuranceOtherRelative(models.Model):
    _name = "insurance.other.relative"
    _description = "Người thân tham gia bảo hiểm khác"

    name = fields.Char("Tên người thân", required=True)
    identify_number = fields.Char("Số CCCD")
    employee_id = fields.Many2one("hr.employee", "Nhân viên")
    birth_date = fields.Date("Ngày sinh")
    gender = fields.Selection(
        [("male", "Nam"), ("female", "Nữ")], default="male", string="Giới tính"
    )
    relationship = fields.Selection(
        [
            ("child", "Con"),
            ("couple", "Vợ/ Chồng"),
            ("parent", "Cha/ Mẹ"),
            ("other", "Khác"),
        ],
        default="child",
        string="Mối quan hệ",
    )
    package_int = fields.Integer(string="Gói tham gia")
    start_date = fields.Date("Thời gian bắt đầu")
    end_date = fields.Date("Thời gian kết thúc")
    object = fields.Selection(
        [("voluntary", "Tự nguyện"), ("free", "Miễn phí")],
        default="free",
        string="Đối tượng",
    )
    phone = fields.Char("Số điện thoại")
