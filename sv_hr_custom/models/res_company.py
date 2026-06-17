from odoo import fields, models, api


class ResCompany(models.Model):
    _inherit = "res.company"

    _sql_constraints = [
        ("uniq_code", "unique(code)", "Mã công ty phải là duy nhất!"),
        ("uniq_name", "unique(name)", "Tên công ty phải là duy nhất!"),
    ]

    code = fields.Char("Mã công ty")
    banner_ids = fields.Many2many("ir.attachment", string="Banners")

    @api.model
    def get_company_banners(self):
        company = self.env.company
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        banners = []
        for att in company.banner_ids:
            att.write({"public": True})
            url = f"{base_url}/web/content/{att.id}"
            image_url = f"{base_url}/web/image/ir.attachment/{att.id}/datas"
            banners.append(
                {
                    "id": att.id,
                    "name": att.name,
                    "mimetype": att.mimetype,
                    "url": url,
                    "image_url": image_url,
                }
            )

        return {
            "company_id": company.id,
            "company_name": company.name,
            "banners": banners,
        }
