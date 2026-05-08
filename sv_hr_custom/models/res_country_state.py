# -*- coding:utf-8 -*-

from odoo import models, api


class ResCountryState(models.Model):

    _inherit = 'res.country.state'

    @api.depends('country_id')
    def _compute_display_name(self):
        for record in self:
            record.display_name = f"{record.name}"
