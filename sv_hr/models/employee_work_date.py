# -*- coding:utf-8 -*-
from odoo import fields, models


class EmployeeWorkDate(models.Model):
    _name = 'employee.work.date'
    _description = 'Ngày đi làm lại của NV'
    _order = 'day_off desc'
    _inherit = ['mail.thread']


    employee_id = fields.Many2one('hr.employee', 'Nhân viên')
    day_off = fields.Date('Ngày nghỉ việc', tracking=True)
    day_work_again = fields.Date('Ngày đi làm lại', tracking=True)
    note = fields.Char('Ghi chú', tracking=True)
