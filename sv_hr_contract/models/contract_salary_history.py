from odoo import fields, models, api
from odoo.exceptions import ValidationError


class ContractSalaryHistory(models.Model):
    _name = "contract.salary.history"
    _description = "Lịch sử điều chỉnh lương"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "adjust_date desc, id desc"

    contract_id = fields.Many2one("hr.version", "Hợp đồng", required=True)
    contract_type_id = fields.Many2one(
        "hr.contract.type", "Loại hợp đồng", related="contract_id.contract_type_id"
    )
    employee_id = fields.Many2one(
        "hr.employee",
        "Nhân viên",
    )
    name = fields.Char("Số chứng từ")
    currency_id = fields.Many2one(
        "res.currency", default=lambda self: self.env.company.currency_id
    )

    adjust_date = fields.Date("Thời gian điều chỉnh")
    wage = fields.Monetary("Lương cơ bản")
    performance_salary = fields.Monetary("Lương hiệu suất", tracking=True)
    shift_meal_allowance = fields.Monetary("Hỗ trợ ăn ca", tracking=True)
    fuel_allowance = fields.Monetary("Hỗ trợ xăng xe", tracking=True)
    phone_allowance = fields.Monetary("Hỗ trợ điện thoại", tracking=True)
    travel_allowance = fields.Monetary("Hỗ trợ đi lại", tracking=True)
    performance_bonus = fields.Monetary("Thưởng hiệu quả công việc", tracking=True)

    computer_allowance = fields.Monetary("Phụ cấp máy tính", tracking=True)
    tools_allowance = fields.Monetary("Phụ cấp CCDC khác", tracking=True)
    concurrent_allowance = fields.Monetary("Phụ cấp kiêm nhiệm", tracking=True)
    night_shift_allowance = fields.Monetary("Phụ cấp làm đêm", tracking=True)
    accommodation_allowance = fields.Monetary("Phụ cấp lưu trú", tracking=True)
    cashier_allowance = fields.Monetary("Phụ cấp thu ngân", tracking=True)
    road_allowance = fields.Monetary("Phụ cấp cung đường", tracking=True)
    special_allowance = fields.Monetary("Phụ cấp đặc thù", tracking=True)
    overtime_allowance = fields.Monetary("Phụ cấp tăng ca", tracking=True)
    other_one_allowance = fields.Monetary("Phụ cấp khác 1", tracking=True)
    other_two_allowance = fields.Monetary("Phụ cấp khác 2", tracking=True)
    other_three_allowance = fields.Monetary("Phụ cấp khác 3", tracking=True)
    negotiable_income = fields.Monetary(
        "Thu nhập thỏa thuận",
        tracking=True,
        compute="compute_negotiable_income",
        store=True,
    )
    total_salary = fields.Monetary(
        "Tổng thu nhập", compute="compute_total_salary", store=True
    )
    # transfer_id = fields.Many2one('staff.transfer', 'Tờ trình')
    attachment_ids = fields.Many2many("ir.attachment", string="File đính kèm")

    @api.depends(
        "wage",
        "performance_salary",
        "shift_meal_allowance",
        "fuel_allowance",
        "phone_allowance",
        "travel_allowance",
        "performance_bonus",
    )
    def compute_negotiable_income(self):
        for rec in self:
            rec.negotiable_income = (
                rec.wage
                + rec.performance_salary
                + rec.shift_meal_allowance
                + rec.fuel_allowance
                + rec.phone_allowance
                + rec.travel_allowance
                + rec.performance_bonus
            )

    @api.depends(
        "negotiable_income",
        "computer_allowance",
        "tools_allowance",
        "concurrent_allowance",
        "special_allowance",
        "cashier_allowance",
        "overtime_allowance",
        "accommodation_allowance",
        "road_allowance",
        "night_shift_allowance",
        "other_one_allowance",
        "other_two_allowance",
        "other_three_allowance",
    )
    def compute_total_salary(self):
        for rec in self:
            rec.total_salary = (
                rec.negotiable_income
                + rec.computer_allowance
                + rec.tools_allowance
                + rec.concurrent_allowance
                + rec.special_allowance
                + rec.cashier_allowance
                + rec.overtime_allowance
                + rec.accommodation_allowance
                + rec.road_allowance
                + rec.night_shift_allowance
                + rec.other_one_allowance
                + rec.other_two_allowance
                + rec.other_three_allowance
            )

    def unlink(self):
        if not self.env.user.has_group("base.group_system"):
            raise ValidationError("Bạn không có quyền xóa bản ghi!")
        return super().unlink()
