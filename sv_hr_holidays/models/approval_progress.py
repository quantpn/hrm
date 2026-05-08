# -*- coding: utf-8 -*-
from odoo import fields, models


class ApproveProgress(models.Model):
    _inherit = 'approval.progress'

    hr_leave_id = fields.Many2one('hr.leave', 'Đơn nghỉ phép')
