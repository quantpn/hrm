from odoo import fields, models
from datetime import datetime, time
from pytz import UTC


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def _get_unusual_days(self, date_from, date_to=None):
        employee_contracts = (
            self.env["hr.version"]
            .sudo()
            .search(
                [
                    ("state", "!=", "cancel"),
                    ("employee_id", "=", self.id),
                    ("contract_date_start", "<=", date_to),
                    "|",
                    ("contract_date_end", "=", False),
                    ("contract_date_end", ">=", date_from),
                ]
            )
        )
        if not employee_contracts:
            return super()._get_unusual_days(date_from, date_to)
        unusual_days = {}
        date_from_date = datetime.strptime(date_from, "%Y-%m-%d %H:%M:%S").date()
        date_to_date = (
            datetime.strptime(date_to, "%Y-%m-%d %H:%M:%S").date() if date_to else None
        )
        for contract in employee_contracts:
            tmp_date_from = max(date_from_date, contract.date_start)
            tmp_date_to = (
                min(date_to_date, contract.date_end)
                if contract.date_end
                else date_to_date
            )
            unusual_days.update(
                contract.resource_calendar_id.sudo(False)._get_unusual_days(
                    datetime.combine(
                        fields.Date.from_string(tmp_date_from), time.min
                    ).replace(tzinfo=UTC),
                    datetime.combine(
                        fields.Date.from_string(tmp_date_to), time.max
                    ).replace(tzinfo=UTC),
                    self.company_id,
                )
            )
        return unusual_days
