# -*- coding: utf-8 -*-
from odoo import fields, models


class ApproveProgress(models.Model):
    _inherit = 'approval.progress'

    attendance_explanation_id = fields.Many2one('hr.attendance.explanation', 'Attendance Explain')
