# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCountryDistrict(models.Model):
    _name = 'res.country.district'
    _description = 'Quận/Huyện'

    name = fields.Char(string='Tên Quận/Huyện', required=True)
    code = fields.Char(string='Mã Quận/Huyện')
    state_id = fields.Many2one('res.country.state', string='Tỉnh/Thành phố', required=True)

