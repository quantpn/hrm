from odoo import api, fields, models
from odoo.tools.float_utils import float_round


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    allocation_remaining = fields.Float(
        string="Số ngày phép còn lại",
        compute="_compute_allocation_remaining_float",
        store=False,
    )

    allocation_total = fields.Float(
        string="Tổng số ngày phép",
        compute="_compute_allocation_remaining_float",
        store=False,
    )

    @api.depends("allocation_display", "allocation_remaining_display")
    def _compute_allocation_remaining_float(self):
        for rec in self:
            try:
                rec.allocation_remaining = float(
                    rec.allocation_remaining_display or 0.0
                )
                rec.allocation_total = float(rec.allocation_display or 0.0)
            except (ValueError, TypeError):
                rec.allocation_remaining = 0.0
                rec.allocation_total = 0.0

    def _get_leave_balance_summary(self):
        self.ensure_one()
        today = fields.Date.today()

        allocations = self.env["hr.leave.allocation"].search([
            ("employee_id", "=", self.id),
            ("state", "=", "validate"),
            ("date_from", "<=", today),
            "|",
            ("date_to", "=", False),
            ("date_to", ">=", today),
        ])

        leave_types = allocations.mapped("holiday_status_id")

        consumed_by_employee, _ = self._get_consumed_leaves(leave_types)
        consumed_by_type = consumed_by_employee.get(self, {})

        balances = []

        for leave_type in leave_types:
            remaining_value = 0.0
            approved_value = 0.0
            pending_value = 0.0

            for allocation, values in consumed_by_type.get(
                leave_type, {}
            ).items():
                if allocation and allocation in allocations:
                    remaining_value += values["virtual_remaining_leaves"]
                    approved_value += values["leaves_taken"]
                    pending_value += (
                        values["virtual_leaves_taken"]
                        - values["leaves_taken"]
                    )

            balances.append({
                "leave_type_id": leave_type.id,
                "leave_type_name": leave_type.name,
                "remaining": float_round(
                    remaining_value, precision_digits=2
                ),
                "unit": "hours" if leave_type.request_unit == "hour" else "days",
                "approved": float_round(approved_value, precision_digits=2),
                "pending": float_round(pending_value, precision_digits=2),
            })

        return balances
