# -*- coding:utf-8 -*-
from odoo import fields, models


class Surrogacy(models.Model):
    _name = 'surrogacy.config'
    _description = 'Mang thai hộ'

    name = fields.Char('Tên', required=True)
    code = fields.Char('Mã', required=True)
