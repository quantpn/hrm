# -*- coding:utf-8 -*-
from odoo import fields, models


class SalaryRankCategory(models.Model):
    _name = 'salary.rank.category'
    _description = 'Danh mục cấp bậc lương'

    name = fields.Char(string='Tên rank lương', required=True)
    code = fields.Char(string='Mã rank lương', required=True)
    min_rate = fields.Float(string='Mức lương tối thiểu', required=True)
    max_rate = fields.Float(string='Mức lương tối đa', )
