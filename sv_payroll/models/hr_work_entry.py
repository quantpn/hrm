import pytz

from odoo import api,models,fields

class HrWorkEntry(models.Model):
    _inherit = 'hr.work.entry'

    date_start_compute = fields.Datetime(string='Date Start', compute='_compute_date_start', store=True)
    date_stop_compute = fields.Datetime(string='Date End', compute='_compute_date_end', store=True)

    @api.depends('date_start')
    def _compute_date_start(self):
        for rec in self:
            if rec.date_start:
                user_tz = self.env.user.tz or 'Asia/Ho_Chi_Minh'
                local_tz = pytz.timezone(user_tz)

                date_start = pytz.UTC.localize(rec.date_start) if not rec.date_start.tzinfo else rec.date_start
                date_stop = pytz.UTC.localize(rec.date_start) if not rec.date_start.tzinfo else rec.date_start

                rec.date_start_compute = date_start.astimezone(local_tz).replace(tzinfo=None)
                rec.date_stop_compute = date_stop.astimezone(local_tz).replace(tzinfo=None)
            else:
                rec.date_start_compute = False
                rec.date_stop_compute = False
