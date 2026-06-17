from odoo import fields, models


class OffProcess(models.Model):
    _name = "off.process"
    _description = "Quá trình nghỉ"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    leave_id = fields.Many2one(
        "hr.leave",
        string="Nghỉ phép",
        help="Nghỉ phép liên quan đến quá trình nghỉ này",
        tracking=True,
    )
    name = fields.Char("Lý do/Mô tả", related="leave_id.name", store=True)
    leave_type_id = fields.Many2one(
        "hr.leave.type",
        string="Loại nghỉ phép",
        related="leave_id.holiday_status_id",
        store=True,
    )
    start_date = fields.Date(
        "Từ ngày", related="leave_id.request_date_from", store=True
    )
    end_date = fields.Date("Đến ngày", related="leave_id.request_date_to", store=True)
    number_of_days = fields.Float(
        "Số ngày nghỉ",
        related="leave_id.number_of_days",
        store=True,
        help="Số ngày nghỉ trong quá trình này",
    )
