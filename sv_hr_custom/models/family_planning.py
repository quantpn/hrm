# -*- coding:utf-8 -*-
from odoo import fields, models


class FamilyPlanning(models.Model):
    _name = 'family.planning'
    _description = 'Kế hoạch hóa GĐ'

    name = fields.Char('Tên', required=True)
    code = fields.Char('Mã', required=True)
