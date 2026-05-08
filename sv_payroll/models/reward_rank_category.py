# -*- coding:utf-8 -*-
from odoo import fields, models


class RewardRankCategory(models.Model):
    _name = 'reward.rank.category'
    _description = 'Danh mục cấp bậc thưởng'

    name = fields.Char(string='Tên rank thưởng', required=True)
    code = fields.Char(string='Mã rank thưởng', required=True)
    min_rate = fields.Float(string='Mức thưởng tối thiểu', required=True)
    max_rate = fields.Float(string='Mức thưởng tối đa', )
