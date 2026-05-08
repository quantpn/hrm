# -*- coding:utf-8 -*-
from odoo import fields, models


class ChildbirthCondition(models.Model):
    _name = 'childbirth.condition'
    _description = 'Điều kiện sinh con'

    name = fields.Char('Tên', required=True)
    code = fields.Char('Mã', required=True)
