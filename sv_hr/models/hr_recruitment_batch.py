from odoo import models, fields


class HrRecruitmentBatch(models.Model):
    _name = "hr.recruitment.batch"
    _description = "Recruitment Batch"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char(string="Recruitment session", required=True, tracking=True)
    description = fields.Text(string="Description")
    date_start = fields.Date(string="Date start", required=True)
    date_end = fields.Date(string="Date end", required=True)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("open", "Open"),
            ("close", "Close"),
            ("cancel", "Cancel"),
        ],
        string="State",
        default="draft",
        tracking=True,
    )
