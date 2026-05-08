# -*- coding:utf-8 -*-
from odoo import fields, models, api


class HrDepartureReason(models.Model):
    _inherit = 'hr.departure.reason'

    active = fields.Boolean("Active", default=True)

    @api.model
    def get_infor_departure_reason(self):
        reasons = self.search([])
        result = [
            {
                "id": reason.id,
                "name": reason.name
            }
            for reason in reasons
        ]
        return result
