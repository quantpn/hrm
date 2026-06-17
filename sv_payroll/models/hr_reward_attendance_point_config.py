from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrRewardAttendancePointConfig(models.Model):
    _name = "hr.reward.attendance.point.config"
    _description = "HR Reward Attendance Point Config"

    name = fields.Char(string="Name", required=True)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    start_point = fields.Float(string="Start Point", required=True)
    end_point = fields.Float(string="End Point", required=True)
    bonus_amount = fields.Monetary(string="Bonus Amount", required=True)

    @api.constrains("start_point", "end_point")
    def _check_point_range(self):
        for record in self:
            if record.start_point >= record.end_point:
                raise UserError(
                    _("Start point must be less than end point for %s.") % record.name
                )

            overlapping = self.search(
                [
                    ("company_id", "=", record.company_id.id),
                    ("id", "!=", record.id),
                    "|",
                    "&",
                    ("start_point", "<", record.end_point),
                    ("end_point", ">", record.start_point),
                    "&",
                    ("start_point", ">", record.start_point),
                    ("start_point", "<", record.end_point),
                ]
            )
            if overlapping:
                raise UserError(
                    _(
                        "The range (%s, %s) for %s overlaps with existing range (%s, %s) for %s."
                    )
                    % (
                        record.start_point,
                        record.end_point,
                        record.name,
                        overlapping[0].start_point,
                        overlapping[0].end_point,
                        overlapping[0].name,
                    )
                )
