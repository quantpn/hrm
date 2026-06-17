from odoo import fields, models


class ResCountryWard(models.Model):
    _name = "res.country.ward"
    _description = "Xã/Phường"

    name = fields.Char(string="Tên Xã/Phường", required=True)
    code = fields.Char(string="Mã Xã/Phường")
    district_id = fields.Many2one(
        "res.country.district", string="Quận/Huyện", required=False
    )
    state_id = fields.Many2one(
        "res.country.state", string="Tỉnh/Thành phố", required=True
    )
