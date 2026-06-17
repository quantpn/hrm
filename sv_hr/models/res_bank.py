from odoo import models, fields, api
from odoo.fields import Domain


class ResBank(models.Model):
    _inherit = "res.bank"

    code = fields.Char("Mã ngân hàng", size=64)

    @api.model
    def _name_search(self, name, domain=None, operator="ilike", limit=None, order=None):
        domain = domain or []
        if name:
            search_domain = [
                "|",
                "|",
                ("name", operator, name),
                ("bic", operator, name),
                ("code", operator, name),
            ]
            domain = Domain.and_([domain, search_domain])
        return super()._name_search(name, domain, operator, limit, order)

    @api.depends("name", "code")
    def _compute_display_name(self):
        for rec in self:
            if rec.code:
                rec.display_name = f"[{rec.code}] {rec.name}"
            else:
                rec.display_name = rec.name
