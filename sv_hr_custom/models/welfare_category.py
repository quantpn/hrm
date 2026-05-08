# -*- coding:utf-8 -*-

from odoo import fields, models



class WelfareCategory(models.Model):
    _name = 'welfare.category'
    _description = 'Tên chế độ phúc lợi'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char('Tên phúc lợi', required=True,)
