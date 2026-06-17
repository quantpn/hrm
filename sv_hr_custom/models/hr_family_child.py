from odoo import fields, models


class HrFamilyChild(models.Model):
    _name = "hr.family.child"

    employee_id = fields.Many2one("hr.employee")
    name = fields.Char(string="Tên người phụ thuộc")
    date = fields.Date(string="Ngày sinh")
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
    tax_code = fields.Char(string="Mã số thuế")
    id_card = fields.Char("CCCD")
    number_birth_cer = fields.Char("Số (Giấy khai sinh)")
    book = fields.Char("Quyển số")
    city_place_of_birth = fields.Many2one(
        "res.country.state",
        string="Tỉnh/Thành phố",
    )
    ward_place_of_birth = fields.Many2one(
        "res.country.ward",
        string="Xã/Phường",
        domain="[('state_id', '=', city_place_of_birth)]",
    )
    start_date = fields.Date("Thời gian tính giảm trừ (Từ tháng)")
    end_date = fields.Date("Thời gian tính giảm trừ (Đến tháng)")
    other_attachment_ids = fields.Many2many(
        "ir.attachment",
        "other_relative_file_rel",
        "other_relative_id",
        "attachment_id",
        string="Hồ sơ",
    )
