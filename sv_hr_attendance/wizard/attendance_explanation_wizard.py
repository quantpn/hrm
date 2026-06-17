from odoo import models, api, fields
from odoo.exceptions import ValidationError


class HrAttendanceExplanationWizard(models.TransientModel):
    _name = "hr.attendance.explanation.wizard"
    _description = "Wizard Tạo Giải Trình Công (Dùng Cho Mobile)"
    _inherit = "hr.attendance.explanation"
    _transient_max_hours = 24  # thời gian tồn tại (optional)

    name = fields.Char(string="Mã phiếu", default="GTC transient", readonly=True)
    explanation_date = fields.Date(string="Date to Explain", required=False, copy=False)
    explanation_reason = fields.Selection(
        [
            ("check_in_missing", "Quên chấm đến"),
            ("check_out_missing", "Quên chấm về"),
            ("late", "Đi muộn"),
            ("early_leave", "Về sớm"),
            ("movement", "Ghi nhận công di chuyển"),
            ("collaborate", "Công tác"),
            ("inventory", "Kiểm kê"),
            ("opening", "Khai trương"),
            ("promotion", "Triển khai CTKM"),
            ("overtime", "Tăng ca làm việc"),
            ("other", "Khác"),
        ],
        string="Loại giải trình",
        required=False,
    )
    explained_resource_calendar_id = fields.Many2one(
        "resource.calendar", string="Ca làm việc (Giải trình)", required=False
    )
    address_explanation_ids = fields.Many2many(
        "sv.employee.group",
        "wizard_attendance_explanation_group_rel",
        "wizard_explanation_id",
        "group_id",
        string="Địa điểm công tác",
    )
    evidence_attachment = fields.Many2many(
        "ir.attachment",
        "wizard_evidence_attachment_rel",
        "wizard_evidence_attachment_id",
        "attachment_id",
        "Bằng chứng giải trình",
    )
    x_current_approver_ids = fields.Many2many(
        comodel_name="res.users",
        relation="wizard_attendance_explanation_x_current_approver_rel",
        column1="wizard_id",
        column2="user_id",
        string="Người phê duyệt hiện tại",
    )

    @api.model
    def get_attendance_explanation(self, **kwargs):
        """
        API mobile gọi để tạo bản ghi tạm và trả dữ liệu compute.
        """

        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        vals = kwargs.copy()
        vals.pop("state", None)
        vals["employee_id"] = employee.id
        existing = self.sudo().search(
            [
                ("employee_id", "=", employee.id),
                ("explanation_date", "=", kwargs["explanation_date"]),
                # ('state', '=', 'draft')
            ],
            limit=1,
        )
        if existing:
            existing.write(vals)
            rec = existing
        else:
            rec = self.sudo().create(vals)
        explained_check_in = (
            vals.get("explained_check_in", False)
            if vals.get("explained_check_in", False)
            else rec.actual_check_in
        )
        explained_check_out = (
            vals.get("explained_check_out", False)
            if vals.get("explained_check_out", False)
            else rec.actual_check_out
        )
        self.env.cr.flush()
        rec.invalidate_recordset()
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_explanation_reason = self.fields_get(["explanation_reason"])[
            "explanation_reason"
        ]
        explanation_reason_dict = dict(field_explanation_reason["selection"])
        field_day_type = self.fields_get(["day_type"])["day_type"]
        day_type_dict = dict(field_day_type["selection"])
        field_allocation = self.fields_get(["allocation"])["allocation"]
        allocation_dict = dict(field_allocation["selection"])
        return {
            "id": rec.id,
            "name": rec.name or "",
            "employee_id": rec.employee_id.id,
            "employee_name": rec.employee_id.name or "",
            "employee_code": rec.employee_code or "",
            "company_id": rec.company_id.id if rec.company_id else 0,
            "company_name": rec.company_id.name if rec.company_id else "",
            "division_id": rec.division_id.id if rec.division_id else 0,
            "division_name": rec.division_id.name if rec.division_id else "",
            "department_id": rec.department_id.id if rec.department_id else 0,
            "department_name": rec.department_id.name if rec.department_id else "",
            "group_id": rec.group_id.id if rec.group_id else 0,
            "group_name": rec.group_id.name if rec.group_id else "",
            "job_id": rec.job_id.id if rec.job_id else 0,
            "job_name": rec.job_id.name if rec.job_id else "",
            "explanation_reason": rec.explanation_reason or "",
            "explanation_reason_label": explanation_reason_dict.get(
                rec.explanation_reason, ""
            ),
            "exp_name": rec.exp_name or "",
            "explanation_date": rec.explanation_date if rec.explanation_date else "",
            "is_trial_day": bool(rec.is_trial_day),
            "day_type": rec.day_type or "",
            "day_type_label": day_type_dict.get(rec.day_type, ""),
            "allocation": rec.allocation or "",
            "allocation_label": allocation_dict.get(rec.allocation, ""),
            "actual_resource_calendar_id": rec.actual_resource_calendar_id.id
            if rec.actual_resource_calendar_id
            else 0,
            "actual_resource_calendar_display_name": rec.actual_resource_calendar_id.display_name
            if rec.actual_resource_calendar_id
            else "",
            "actual_check_in": self.to_vn_datetime(rec.actual_check_in),
            "actual_check_out": self.to_vn_datetime(rec.actual_check_out),
            "actual_work": rec.actual_work or 0,
            "explained_resource_calendar_id": rec.explained_resource_calendar_id.id
            if rec.explained_resource_calendar_id
            else 0,
            "explained_resource_calendar_display_name": rec.explained_resource_calendar_id.display_name
            if rec.explained_resource_calendar_id
            else "",
            "work_time_from": rec.work_time_from or 0,
            "work_time_to": rec.work_time_to or 0,
            "arrive_start_time": self.to_vn_datetime(rec.arrive_start_time),
            "arrive_end_time": self.to_vn_datetime(rec.arrive_end_time),
            "leave_start_time": self.to_vn_datetime(rec.leave_start_time),
            "leave_end_time": self.to_vn_datetime(rec.leave_end_time),
            "move_time_in_work": rec.move_time_in_work if rec.move_time_in_work else 0,
            "move_time_out_work": rec.move_time_out_work
            if rec.move_time_out_work
            else 0,
            "move_time": rec.move_time if rec.move_time else 0,
            "explained_check_in": self.to_vn_datetime(explained_check_in),
            "explained_check_out": self.to_vn_datetime(explained_check_out),
            "explanation_work": rec.explanation_work if rec.explanation_work else 0,
            "address_explanation_ids": [
                (addr.id, addr.name) for addr in rec.address_explanation_ids
            ],
            "late_minutes": rec.late_minutes if rec.late_minutes else 0,
            "early_leave_minutes": rec.early_leave_minutes
            if rec.early_leave_minutes
            else 0,
            "overtime_first_start": self.to_vn_datetime(rec.overtime_first_start),
            "overtime_first_end": self.to_vn_datetime(rec.overtime_first_end),
            "overtime_second_start": self.to_vn_datetime(rec.overtime_second_start),
            "overtime_second_end": self.to_vn_datetime(rec.overtime_second_end),
            "hours_of_break": rec.hours_of_break if rec.hours_of_break else 0,
            "number_minutes": rec.number_minutes if rec.number_minutes else 0,
            "coefficient": rec.coefficient if rec.coefficient else 0,
            "overtime_hours": rec.overtime_hours if rec.overtime_hours else 0,
            "overtime_hours_convert": rec.overtime_hours_convert
            if rec.overtime_hours_convert
            else 0,
            "is_holiday": rec.is_holiday if rec.is_holiday else 0,
            "timeoff_hours": rec.timeoff_hours if rec.timeoff_hours else 0,
            "allocated_buffer_hours": rec.allocated_buffer_hours
            if rec.allocated_buffer_hours
            else 0,
            "move_time_in_salary": rec.move_time_in_salary
            if rec.move_time_in_salary
            else 0,
            "salary_hours": rec.salary_hours if rec.salary_hours else 0,
            "state": rec.state or "",
            "state_label": selection_dict.get(rec.state, ""),
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = "GTC transient"
        return super().create(vals_list)

    def write(self, vals):
        return super().write(vals)
