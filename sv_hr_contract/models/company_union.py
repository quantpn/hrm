from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CompanyUnion(models.Model):
    _name = "company.union"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Company Union"

    name = fields.Char("Name", required=True)
    currency_id = fields.Many2one(
        "res.currency",
        "Currency",
        default=lambda self: self.env.company.currency_id,
        readonly=True,
    )
    value_allowance = fields.Monetary(
        "Value Allowance", required=True, tracking=True, default=0.0
    )
    department_ids = fields.Many2many(
        "hr.department", string="Department", required=True, tracking=True
    )
    job_position_ids = fields.Many2many(
        "hr.job.position", string="Job Position", required=True, tracking=True
    )

    @api.constrains("job_position_ids")
    def _check_overlap(self):
        for record in self:
            existing_unions = self.env["company.union"].search(
                [("job_position_ids", "in", record.job_position_ids.ids)]
            )
            existing_unions = existing_unions - record
            if existing_unions:
                raise ValidationError(
                    _(
                        "A Company Union with overlapping Job Positions already exists. Please ensure there are no conflicts before creating this record."
                    )
                )
