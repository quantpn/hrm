from odoo import models, fields


class CompanyBranchConfig(models.Model):
    _name = "company.branch.config"
    _description = "Company Branch Config"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Branch Name", required=True, tracking=True)
    legal_emp_id = fields.Many2one(
        "hr.employee", string="Legal Representative", tracking=True
    )
    hr_job_position_id = fields.Many2one(
        "hr.job.position",
        string="HR Job Position",
        related="legal_emp_id.job_position_id",
        store=True,
        readonly=False,
    )
    area_selection = fields.Selection(
        [
            ("north", "Northern Region"),
            ("central", "Central Region"),
            ("south", "Southern Region"),
        ],
        string="Branch",
    )
    tax_code = fields.Char(string="Tax Code", tracking=True)
    head_office = fields.Char(string="Head Office")
