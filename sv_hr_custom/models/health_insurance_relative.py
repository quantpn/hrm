from odoo import fields, models


class HealthInsuranceRelative(models.Model):
    _name = "health.insurance.relative"
    _description = "Người thân tham gia bảo hiểm sức khỏe"

    name = fields.Char("Tên người thân", required=True)
    health_insurance_id = fields.Many2one("sv.health.insurance", "Bảo hiểm sức khỏe")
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
    package = fields.Integer(string="Gói tham gia")
    start_date = fields.Date("Thời gian bắt đầu")
    end_date = fields.Date("Thời gian kết thúc")
    object = fields.Selection(
        [("voluntary", "Tự nguyện"), ("free", "Miễn phí")],
        default="free",
        string="Đối tượng",
    )
    phone = fields.Char("Số điện thoại")
