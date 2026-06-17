from odoo import api, models
from odoo.fields import Domain


class Users(models.Model):
    _inherit = "res.users"

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, **kwargs):
        domain = domain or []
        name_domain = []

        department_id = self.env.context.get("filter_department_id")
        if department_id:
            employees = (
                self.env["hr.employee"]
                .sudo()
                .search(
                    [
                        ("department_id", "=", department_id),
                        (
                            "user_id",
                            "!=",
                            False,
                        ),  # Chỉ lấy những nhân viên có liên kết User
                    ]
                )
            )
            user_ids = employees.mapped("user_id").ids
            name_domain = [("id", "in", user_ids)]

        if name_domain:
            domain = Domain.and_([domain, name_domain])

        return super()._search(
            domain, offset=offset, limit=limit, order=order, **kwargs
        )
