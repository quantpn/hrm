# -*- coding:utf-8 -*-

from odoo import fields, models


class HrAsset(models.Model):
    _name = 'hr.asset'
    _description = 'Tài sản và CCDC'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    code = fields.Char('Mã tài sản/ CCDC', required=True)
    name = fields.Char('Tên tài sản/ CCDC', required=True)
    uom_id = fields.Many2one('uom.uom', 'Đơn vị')
    model = fields.Char('Mẫu')
    serial = fields.Char('Số seri')
    color = fields.Char('Màu')
    qty = fields.Integer('Số lượng')
    value = fields.Float('Giá trị')
    employee_id = fields.Many2one('hr.employee', 'Người nhận', tracking=True)
    active = fields.Boolean('Đang hoạt động', default=True)
