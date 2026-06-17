from odoo import fields, models


class StaffingPlanLine(models.Model):
    _name = "staffing.plan.line.office"
    _description = "Định biên nhân sự chi tiết văn phòng"
    _order = "sequence,department_id,group_id asc"

    plan_id = fields.Many2one("staffing.plan", "Định biên")
    sequence = fields.Integer("STT", default=1)
    # division_id = fields.Many2one('sv.division', 'Khối', )
    department_id = fields.Many2one(
        "hr.department",
        "Khu vực/Phòng ban",
    )
    division_id = fields.Many2one(
        "sv.division", related="department_id.division_id", string="Khối"
    )
    group_id = fields.Many2one("sv.employee.group", "Nhóm/Chi nhánh")
    job_id = fields.Many2one(
        "hr.job",
        "Chức danh",
    )

    approve_hn = fields.Integer("Định biên_VPHN", help="Định biên_VPHN", default=0)
    approve_th = fields.Integer("Định biên_VPTH", help="Định biên_VPTH", default=0)
    approve_total = fields.Integer(
        "Định biên được duyệt",
    )

    current_hn = fields.Integer("VPHN_Hiện tại", help="VPHN_Hiện tại", default=0)
    current_th = fields.Integer("VPTH_Hiện tại", help="VPTH_Hiện tại", default=0)
    current_total = fields.Integer(
        "Số lượng hiện tại",
    )

    boundary_hn = fields.Integer("Chênh lệch_VPHN", help="Chênh lệch_VPHN", default=0)
    boundary_th = fields.Integer("Chênh lệch_VPTH", help="Chênh lệch_VPTH", default=0)
    boundary_total = fields.Integer(
        "Thừa/ thiếu định biên",
    )
    usage_rate = fields.Float(
        "% Sử dụng định biên",
    )
    usage_hn = fields.Float(
        "% Sử dụng định biên VPHN",
    )
    usage_th = fields.Float(
        "% Sử dụng định biên VPTH",
    )
    note = fields.Char("Ghi chú")
    line_summary = fields.Boolean("Báo cáo tổng quát", default=False)
