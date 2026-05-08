# -*- coding:utf-8 -*-

from odoo import fields, models, api



class TypeRewardDiscipline(models.Model):
    _name = 'type.reward.discipline'
    _description = 'Cách thức khen thưởng/kỷ luật'
    _inherit = ['mail.thread', 'mail.activity.mixin']


    name = fields.Char('Cách thức', required=True)
    code = fields.Char('Mã Cách thức', required=False)
    area = fields.Selection([('reward', 'Khen thưởng'), ('discipline', 'Kỷ luật'), ('both', 'Chung')], default='both',
                              string='Phạm vi áp dụng', required=True)

    @api.model
    def get_infor_reward_discipline(self):
        records = self.sudo().search([])
        result = [
            {
                "id": rec.id,
                "name": rec.name,
                "code": rec.code,
            }
            for rec in records
        ]
        return result
