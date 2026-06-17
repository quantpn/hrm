from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    report_header_image = fields.Binary("Report Header")
    address_head_office = fields.Text("Address Details")
    representative_office_address = fields.Text("Representative office address")
    first_registration_time = fields.Date("First registration time")
    last_time_registration = fields.Date("The last time of registration")
    owner_id = fields.Many2one("hr.employee", "Owners")
    legal_emp_id = fields.Many2one("hr.employee", "Legal Representative")
    job_position_id = fields.Many2one(related="owner_id.job_id", string="Job Position")
    code = fields.Char("Code")
