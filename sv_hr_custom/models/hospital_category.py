# -*- coding:utf-8 -*-
from odoo import fields, models


class HospitalCategory(models.Model):
    _name = 'hospital.category'
    _description = 'Danh mục bệnh viện'

    name = fields.Char('Tên bệnh viện', required=True)
    code = fields.Char('Mã bệnh viện', required=True)
    province_code = fields.Char('Mã tỉnh', required=True)
