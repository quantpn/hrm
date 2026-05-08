# -*- coding: utf-8 -*-
from odoo import fields, models


class Model(models.Model):
    _inherit = 'ir.model'

    # Các cột này dùng để theo dõi bản ghi sửa đổi trạng thái
    state_field = fields.Char('State field')
    state_draft = fields.Char('State draft')
    state_approval = fields.Char('State approval')
    state_approved = fields.Char('State approved')
    state_rejected = fields.Char('State rejected')
    state_cancel = fields.Char('State cancel')
