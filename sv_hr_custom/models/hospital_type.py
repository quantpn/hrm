# -*- coding:utf-8 -*-
from odoo import fields, models


class HospitalType(models.Model):
    _name = 'hospital.type'
    _description = 'Tuyến bệnh viện'

    name = fields.Char('Tên', required=True)
    code = fields.Char('Mã', required=True)
