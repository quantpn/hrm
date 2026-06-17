from odoo import models, api, fields
from odoo.exceptions import ValidationError


class HrLeaveWizard(models.TransientModel):
    _name = "hr.leave.wizard"
    _description = "Wizard Tạo Đơn nghỉ phép (Dùng Cho Mobile)"
    _inherit = "hr.leave"
    _transient_max_hours = 24

    name = fields.Char(string="Đơn nghỉ phép", default="Xin nghỉ phép", readonly=True)
    att_file = fields.Many2many(
        "ir.attachment",
        "wizard_att_overtime_file_rel",
        "wizard_overtime_file_id",
        "attachment_id",
        "Đính kèm file",
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "wizard_approver_leave_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )

    @api.model
    def get_hr_leave_details(self, **kwargs):
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )
        vals = kwargs.copy()
        vals["employee_id"] = employee.id
        leave_tmp = self.env["hr.leave"].new(vals)
        leave_tmp._compute_duration_display()
        result = []
        result.append(
            {
                "duration_display": leave_tmp.duration_display
                if leave_tmp.duration_display
                else "",
                "compensation_work_normal": leave_tmp.compensation_work_normal
                if leave_tmp.compensation_work_normal
                else 0.0,
                "real_number_work": leave_tmp.real_number_work
                if leave_tmp.real_number_work
                else 0.0,
                "number_work": leave_tmp.number_work,
            }
        )

        return {"records": result}

    @api.model
    def get_overtime_register_details(self, **kwargs):
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )
        vals = kwargs.copy()
        vals["employee_id"] = employee.id
        leave_tmp = self.env["hr.leave"].new(vals)
        result = []

        result.append(
            {
                "coefficient": leave_tmp.coefficient if leave_tmp.coefficient else 0,
                "number_minutes": leave_tmp.number_minutes
                if leave_tmp.number_minutes
                else 0.0,
                "hours_of_break": leave_tmp.hours_of_break
                if leave_tmp.hours_of_break
                else 0.0,
                "hours_overtime": leave_tmp.hours_overtime
                if leave_tmp.hours_overtime
                else 0.0,
                "request_hour_from": leave_tmp.request_hour_from
                if leave_tmp.request_hour_from
                else 0,
                "request_hour_to": leave_tmp.request_hour_to
                if leave_tmp.request_hour_to
                else 0,
                "duration_display": leave_tmp.duration_display
                if leave_tmp.duration_display
                else "",
            }
        )

        return {"records": result}
