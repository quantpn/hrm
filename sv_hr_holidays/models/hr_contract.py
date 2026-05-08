from odoo import _, fields, models

class HrContract(models.Model):

    _inherit = "hr.contract"

    def action_create_leave_allocation(self):
        self.ensure_one()
        LeaveType = self.env['hr.leave.type']
        leave_type = LeaveType.search([('x_leave_type_code', '=', 'P')], limit=1)
        if not leave_type:
            raise ValueError(_("Không tìm thấy loại phép năm có mã 'P'."))
        plan = self.env['hr.leave.accrual.plan'].search(
            [('code', '=', 'KHTLN')],
            limit=1
        )

        view_id = self.env.ref('hr_holidays.hr_leave_allocation_view_form_manager').id
        return {
            'type': 'ir.actions.act_window',
            'name': _('Tạo phân bổ phép tích lũy'),
            'res_model': 'hr.leave.allocation',
            'view_mode': 'form',
            'view_id': view_id,
            'target': 'current',
            'context': {
                'default_holiday_status_id': leave_type.id,
                'default_employee_id': self.employee_id.id,
                'default_allocation_type': 'accrual',
                'default_accrual_plan_id': plan.id if plan else False,
                'default_date_start': fields.Date.today(),
                'default_number_of_days': 1.0,
                'default_number_of_days_display': 1.0,
            },
        }
