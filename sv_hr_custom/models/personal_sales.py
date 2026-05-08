# -*- coding:utf-8 -*-

from odoo import fields, models


class PersonalSales(models.Model):
    _name = 'personal.sales'
    _description = 'Doanh số cá nhân'

    plan_id = fields.Many2one('staffing.plan', string='Định biên nhân sự')
    company_id = fields.Many2one('res.company', string='Chi nhánh')
    group_id = fields.Many2one('sv.employee.group', 'Chi nhánh')
    code = fields.Char('Mã chi nhánh', related='group_id.group_code')
    sales = fields.Float(string='Doanh số cá nhân')
