# -*- coding:utf-8 -*-
from odoo import fields, models


class EthnicityCategory(models.Model):
    _name = 'ethnicity.category'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Danh mục dân tộc'

    _sql_constraints = [
        ('uniq_name', 'unique(name)', 'Tên dân tộc phải là duy nhất!'),
    ]

    name = fields.Char('Tên dân tộc', required=True)
