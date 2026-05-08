# -*- coding:utf-8 -*-
from odoo import fields, models


class DiseaseType(models.Model):
    _name = 'disease.type'
    _description = 'Mã bệnh'

    name = fields.Char('Tên bệnh', required=True)
    code = fields.Char('Mã bệnh', required=True)
