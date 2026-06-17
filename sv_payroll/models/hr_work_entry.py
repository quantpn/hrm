import pytz

from odoo import api, models, fields


class HrWorkEntry(models.Model):
    _inherit = "hr.work.entry"

    date_start_compute = fields.Datetime(
        string="Date Start", compute="_compute_date_start_stop", store=True
    )
    date_stop_compute = fields.Datetime(
        string="Date End", compute="_compute_date_start_stop", store=True
    )

    @api.depends("date_from", "date_to")
    def _compute_date_start_stop(self):
        for rec in self:
            if rec.date_from:
                user_tz = self.env.user.tz or "Asia/Ho_Chi_Minh"
                local_tz = pytz.timezone(user_tz)

                date_start = (
                    pytz.UTC.localize(rec.date_from)
                    if not rec.date_from.tzinfo
                    else rec.date_from
                )
                date_stop = (
                    pytz.UTC.localize(rec.date_to)
                    if not rec.date_to.tzinfo
                    else rec.date_to
                )

                rec.date_start_compute = date_start.astimezone(local_tz).replace(
                    tzinfo=None
                )
                rec.date_stop_compute = date_stop.astimezone(local_tz).replace(
                    tzinfo=None
                )
            else:
                rec.date_start_compute = False
                rec.date_stop_compute = False
