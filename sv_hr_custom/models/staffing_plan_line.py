from odoo import fields, models


class StaffingPlanLine(models.Model):
    _name = "staffing.plan.line"
    _description = "Định biên nhân sự chi tiết"
    _order = "sequence,department_id,group_id asc"

    plan_id = fields.Many2one("staffing.plan", "Định biên")

    sequence = fields.Integer("STT", default=1)
    group_id = fields.Many2one("sv.employee.group", "Chi nhánh")
    department_id = fields.Many2one(
        "hr.department",
        "Khu vực",
    )
    code = fields.Char("Mã CN", related="group_id.group_code")
    classify = fields.Char(related="group_id.classify", string="Hạng")
    approve_director = fields.Integer(
        "Định biên_Giám đốc khu vực", help="Số lượng gđ khu vực", default=0
    )
    approve_manager = fields.Integer(
        "Định biên_Quản lý chi nhánh",
        help="Số lượng QL chi nhánh",
    )
    approve_assistant = fields.Integer(
        "Định biên_Trợ Lý chi nhánh",
        help="Số lượng Trợ lý chi nhánh",
    )
    approve_sale = fields.Integer(
        "Định biên_NV tư vấn BH",
    )
    approve_cashier = fields.Integer(
        "Định biên_Thu ngân",
    )
    approve_receptionist = fields.Integer(
        "Định biên_Tiếp đón khách hàng",
    )
    approve_total = fields.Integer(
        "Tổng định biên được phê duyệt",
    )

    current_director = fields.Integer(
        "Giám đốc khu vực_Hiện tại", help="Số lượng gđ khu vực", default=0
    )
    current_manager = fields.Integer(
        "Quản lý chi nhánh_Hiện tại",
        help="Số lượng QL chi nhánh",
    )
    current_assistant = fields.Integer(
        "Trợ Lý chi nhánh_Hiện tại",
        help="Số lượng Trợ lý chi nhánh",
    )
    current_sale = fields.Integer(
        "NV tư vấn BH_Hiện tại",
    )
    current_cashier = fields.Integer(
        "Thu ngân_Hiện tại",
    )
    current_receptionist = fields.Integer(
        "Tiếp đón khách hàng_Hiện tại",
    )
    current_total = fields.Integer(
        "Tổng số lượng hiện tại",
    )

    boundary_director = fields.Integer(
        "Chênh lệch_Giám đốc khu vực", help="Số lượng gđ khu vực", default=0
    )
    boundary_manager = fields.Integer(
        "Chênh lệch_Quản lý chi nhánh",
        help="Số lượng QL chi nhánh",
    )
    boundary_assistant = fields.Integer(
        "Chênh lệch_Trợ lý chi nhánh",
        help="Số lượng Trợ lý chi nhánh",
    )
    boundary_sale = fields.Integer("Chênh lệch_NV tư vấn BH")
    boundary_cashier = fields.Integer(
        "Chênh lệch_Thu ngân",
    )
    boundary_receptionist = fields.Integer(
        "Chênh lệch_Tiếp đón khách hàng",
    )

    number_staff = fields.Integer(
        "Thừa/ thiếu định biên",
    )
    usage_rate = fields.Float(
        "% Sử dụng định biên",
    )
    note = fields.Char("Ghi chú")
