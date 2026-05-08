# -*- coding:utf-8 -*-
from odoo import fields, models


class BeneficiaryGroup(models.Model):
    _name = 'beneficiary.group'
    _description = 'Nhóm hưởng'

    name = fields.Char('Tên', required=True)
    code = fields.Char('Mã', required=True)

