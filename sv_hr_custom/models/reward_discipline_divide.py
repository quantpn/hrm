# -*- coding:utf-8 -*-

from odoo import fields, models, api



class TypeRewardDiscipline(models.Model):
    _name = 'reward.discipline.divide'
    _description = 'Cách chia khen thưởng/kỷ luật'
    _inherit = ['mail.thread', 'mail.activity.mixin']


    name = fields.Char('Cách chia', required=True)
    code = fields.Char('Mã Cách chia', required=False)

    @api.model
    def get_infor_reward_discipline_divide(self):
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
