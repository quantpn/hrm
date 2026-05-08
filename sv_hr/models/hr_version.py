# -*- coding:utf-8 -*-
from odoo import fields, models, _



class HrVersion(models.Model):

    _inherit = 'hr.version'

    marital = fields.Selection(
        default=False, required=False
    )
    def _get_marital_status_selection(self):
        return [
            ('single', _('Đơn thân')),
            ('married', _('Đã kết hôn')),
            ('unmarried', _('Chưa kết hôn')),
            ('other', _('Khác')),
        ]
