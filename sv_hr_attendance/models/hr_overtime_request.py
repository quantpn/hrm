from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class HrOvertime(models.Model):
    _name = "hr.overtime.request"
    _description = "Employee Overtime Request"

    employee_id = fields.Many2one("hr.employee", string="Employee Name")
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Employee Code"
    )
    department_id = fields.Many2one(
        "hr.department", string="Department", related="employee_id.department_id"
    )
    job_position_id = fields.Many2one(
        "hr.job.position", string="Job Position", related="employee_id.job_position_id"
    )
    date_from = fields.Date(string="From", required=True)
    date_to = fields.Date(string="To", required=True)
    reason = fields.Text(string="Reason", required=True)
    refuse_reason = fields.Text(string="Refuse reason")

    state = fields.Selection(
        [("waiting", "Waiting"), ("approve", "Approve"), ("refuse", "Refuse")],
        default="waiting",
        string="Work Status",
    )

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for record in self:
            if (
                record.date_to
                and record.date_from
                and record.date_to < record.date_from
            ):
                raise ValidationError(
                    _("End date must be after or equal to start date.")
                )

    def action_approve(self):
        self.state = "approve"

    def action_refuse(self):
        self.state = "refuse"

    def action_refuse_add_reason(self, reason):
        if not reason:
            raise ValidationError(_("Reason must not be empty."))
        self.refuse_reason = reason
        self.action_refuse()
