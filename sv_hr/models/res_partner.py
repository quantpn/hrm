from odoo import api, models, fields


class ResPartner(models.Model):
    _inherit = "res.partner"

    tz = fields.Selection(tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "tz" not in vals or not vals["tz"]:
                vals["tz"] = "Asia/Ho_Chi_Minh"
        return super().create(vals_list)
