from odoo import fields, models


class WorkStatusHistory(models.Model):
    _name = "work.status.history"
    _description = "Lịch sử tình trạng nhân viên"
    _order = "create_date desc, id desc"

    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    old_work_status = fields.Selection(
        [
            ("working", "ON (đang làm việc)"),
            ("quited", "OFF (đã nghỉ việc)"),
            ("maternity_leave", "Tạm dừng (TS)"),
            ("sick_leave", "Tạm dừng (ốm đau)"),
            ("not_pay_leave", "Tạm dừng (KL)"),
        ],
        string="Tình trạng cũ",
    )
    new_work_status = fields.Selection(
        [
            ("working", "ON (đang làm việc)"),
            ("quited", "OFF (đã nghỉ việc)"),
            ("maternity_leave", "Tạm dừng (TS)"),
            ("sick_leave", "Tạm dừng (ốm đau)"),
            ("not_pay_leave", "Tạm dừng (KL)"),
        ],
        string="Tình trạng nhân viên",
        help="Tình trạng mới",
    )
    effective_date = fields.Date(
        "Ngày hiệu lực",
    )
    start_date = fields.Date(
        "Từ ngày",
    )
    end_date = fields.Date(
        "Đến ngày",
    )
