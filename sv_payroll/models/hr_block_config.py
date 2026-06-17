from odoo import models, fields


class BlockConfig(models.Model):
    _name = "hr.block.config"
    _description = "HR Block Config"

    name = fields.Char("Name")
    value = fields.Integer("Value")
    late_early_minutes = fields.Integer("Block Late Early", default=0)
