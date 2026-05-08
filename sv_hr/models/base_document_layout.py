# -*- coding: utf-8 -*-
from odoo import fields, models


class BaseDocumentLayout(models.TransientModel):
    _inherit = 'base.document.layout'

    report_header_image = fields.Binary(related='company_id.report_header_image', string='Report Header')
