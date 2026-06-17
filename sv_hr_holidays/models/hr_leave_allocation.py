from odoo import models, fields, _, api
import logging
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class HrLeaveAllocation(models.Model):
    _inherit = "hr.leave.allocation"

    number_of_days_display = fields.Float(
        "Duration in days", compute="_compute_number_of_days_display", store=True
    )
    compensatory_rest_ids = fields.One2many(
        "hr.compensatory.rest", "allocation_id", string="Lịch sử tồn nghỉ bù"
    )
    is_compensatory = fields.Boolean(
        string="Là quỹ nghỉ bù", compute="_compute_is_compensatory", store=True
    )
    nextcall = fields.Date(tracking=True)
    lastcall = fields.Date(tracking=True)

    @api.depends("holiday_status_id")
    def _compute_is_compensatory(self):
        for rec in self:
            if (
                rec.holiday_status_id
                and rec.holiday_status_id.x_leave_type_code == "NB"
            ):
                rec.is_compensatory = True
            else:
                rec.is_compensatory = False

    # def _process_accrual_plans(self, date_to=False, force_period=False, log=True):
    #     super_result = super()._process_accrual_plans(date_to=date_to, force_period=force_period, log=log)
    #     today = fields.Date.today()
    #     for allocation in self:
    #         accrual_plan = allocation.accrual_plan_id
    #         for level in accrual_plan.level_ids:
    #             if allocation.expiring_carryover_days > 0 and level.warning_of_accrual_validity:
    #                 self._warn_expiring_carryover(allocation, level, today)
    #     return super_result

    def _warn_expiring_carryover(self, allocation, level, today):
        if not allocation.carried_over_days_expiration_date:
            return
        warn_type = level.warning_of_accrual_validity_type
        if warn_type == "day":
            should_warn = True
        elif warn_type == "month":
            should_warn = today.day == 1
        else:
            should_warn = False

        if not should_warn:
            return

        expiring_days = max(
            0, allocation.expiring_carryover_days - allocation.leaves_taken
        )
        employee = allocation.employee_id
        expiration_date = allocation.carried_over_days_expiration_date

        if expiring_days > 0 and employee.user_id and employee.user_id.partner_id:
            message_body = _(
                "⚠️ Bạn còn <b>%s ngày phép</b> sẽ hết hạn vào <b>%s</b>. Vui lòng sử dụng trước thời hạn.",
                expiring_days,
                expiration_date.strftime("%d/%m/%Y"),
            )
            if employee.user_id.partner_id not in employee.message_partner_ids:
                employee.message_subscribe(partner_ids=[employee.user_id.partner_id.id])
            employee.message_post(
                body=message_body,
                partner_ids=[employee.user_id.partner_id.id],
                message_type="comment",
                subtype_xmlid="mail.mt_comment",
            )

    @api.depends("number_of_days")
    def _compute_number_of_days_display(self):
        for allocation in self:
            allocation.number_of_days_display = allocation.number_of_days
            if (
                allocation.allocation_type == "accrual"
                and not allocation.number_of_days_display
            ):
                allocation.number_of_days_display = 1.0

    # Cron for validate allocation once time manually
    def action_cron_validate_allocation(self):
        allocations = self.env["hr.leave.allocation"].search(
            [("state", "=", "confirm")]
        )
        for allocation in allocations:
            allocation.action_validate()
        return True

    def refuse_all_allocation(self):
        for rec in self:
            rec.action_refuse()

    @api.constrains(
        "employee_id",
        "holiday_status_id",
        "allocation_type",
        "state",
        "accrual_plan_id",
    )
    def _check_unique_accrual_allocation(self):
        for rec in self:
            if (
                rec.allocation_type == "accrual"
                and rec.employee_id
                and rec.holiday_status_id
            ):
                domain = [
                    ("id", "!=", rec.id),
                    ("employee_id", "=", rec.employee_id.id),
                    ("holiday_status_id", "=", rec.holiday_status_id.id),
                    ("allocation_type", "=", "accrual"),
                    ("accrual_plan_id", "=", rec.accrual_plan_id.id),
                    ("state", "=", "validate"),
                ]
                overlap = self.search_count(domain)
                if overlap:
                    raise ValidationError(
                        _(
                            "Nhân viên %s đã có một bản ghi phân bổ tích lũy cho loại nghỉ '%s'. Vui lòng kiểm tra lại!"
                        )
                        % (rec.employee_id.name, rec.holiday_status_id.name)
                    )

    @api.model_create_multi
    def create(self, vals_list):
        # Gọi hàm tạo với danh sách vals_list, hàm sẽ trả về một recordset các allocations
        allocations = super().create(vals_list)
        today = fields.Date.today()
        for allocation in allocations:
            contract = self.env["hr.version"].search(
                [
                    ("employee_id", "=", allocation.employee_id.id),
                    ("contract_date_start", "<=", today),
                    "|",
                    ("contract_date_end", ">=", today),
                    ("contract_date_end", "=", False),
                ],
                limit=1,
                order="contract_date_start desc",
            )

            if contract:
                creator_name = self.env.user.name
                days = allocation.number_of_days
                start_date = (
                    allocation.date_from.strftime("%d/%m/%Y")
                    if allocation.date_from
                    else _("Chưa xác định")
                )
                log_message = _("Người tạo: %s. Phân bổ: %s ngày. Ngày bắt đầu: %s") % (
                    creator_name,
                    days,
                    start_date,
                )

                contract.message_post(body=log_message)

        return allocations
