from odoo import api, fields, models, _


class ContractAddendum(models.Model):
    _name = "hr.contract.addendum"
    _description = "Contract Addendum"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(
        string="Addendum Number", required=True, copy=False, compute="_compute_name"
    )

    branch = fields.Selection(
        [("1", "Northern Region"), ("2", "Southern Region"), ("3", "Central Region")],
        string="Branch",
        required=True,
    )
    department_id = fields.Many2one("hr.department", string="Department", required=True)
    job_position_id = fields.Many2one(
        "hr.job.position", string="Job Position", required=True
    )

    addendum_line_ids = fields.One2many(
        "hr.contract.addendum.line", "addendum_id", string="Addendum Lines"
    )

    @api.depends("branch", "department_id", "job_position_id")
    def _compute_name(self):
        for record in self:
            record.name = _("Addendum-%s-%s-%s") % (
                record.branch,
                record.department_id.name,
                record.job_position_id.name,
            )
