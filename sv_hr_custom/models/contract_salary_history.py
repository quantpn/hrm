# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
from odoo import models,fields


class ContractSalaryHistory(models.Model):
    _inherit = 'contract.salary.history'

    transfer_id = fields.Many2one('staff.transfer', 'Tờ trình')
