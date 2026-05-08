# -*- coding:utf-8 -*-
from odoo import fields, models


class SvHouseholdCategory(models.Model):
    _name = 'household.category'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Danh mục hộ kinh doanh'

    _sql_constraints = [
        ('uniq_name', 'unique(name)', 'Tên hộ kinh doanh phải là duy nhất!'),
    ]

    name = fields.Char('Tên hộ kinh doanh', required=True)
    owner = fields.Char('Chủ hộ', required=True)
    address = fields.Char('Địa chỉ', required=True)
