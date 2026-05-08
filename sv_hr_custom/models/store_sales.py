# -*- coding:utf-8 -*-

from odoo import fields, models


class StoreSales(models.Model):
    _name = 'store.sales'
    _description = 'Doanh số cửa hàng'

    plan_id = fields.Many2one('staffing.plan', string='Định biên nhân sự')
    company_id = fields.Many2one('res.company', string='Chi nhánh')
    group_id = fields.Many2one('sv.employee.group', 'Chi nhánh')
    code = fields.Char('Mã chi nhánh', related='group_id.group_code')
    sales = fields.Float(string='Doanh số khoán chi nhánh')
