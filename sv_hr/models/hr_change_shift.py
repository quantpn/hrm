from odoo import fields, models, api


class HrChangeShift(models.Model):
    _name = "hr.change.shift"
    _description = "Change work shifts"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"

    name = fields.Char("Employee Code", compute="_compute_name", store=True)
    employee_id = fields.Many2one("hr.employee", "Employeee", required=True)
    date = fields.Date("Date", required=True)
    shift_id = fields.Many2one(
        "resource.calendar", "Work shifts", required=True, ondelete="restrict"
    )
    note = fields.Char("Note")

    @api.depends("employee_id", "date")
    def _compute_name(self):
        for record in self:
            if record.employee_id and record.employee_id.name and record.date:
                record.name = (
                    record.employee_id.name + "_" + record.date.strftime("%d/%m/%Y")
                )
            else:
                record.name = "New Change Shift"
