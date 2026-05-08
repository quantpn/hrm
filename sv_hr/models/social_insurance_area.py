# -*- coding:utf-8 -*-
from odoo import fields, models


class EthnicityCategory(models.Model):
    _name = 'social.insurance.area'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Vùng đóng bhxh'

    name = fields.Char('Vùng đóng bhxh', required=True)
