from odoo import fields, models, _, api
from odoo.exceptions import ValidationError


class AreaCategory(models.Model):
    _name = "area.category"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Danh mục khu vực"

    _sql_constraints = [
        ("uniq_name", "unique(name)", "Tên khu vực phải là duy nhất!"),
    ]

    name = fields.Char(string="Tên khu vực", required=True, tracking=True)
    code = fields.Char("Mã khu vực", tracking=True)
    coefficient_ids = fields.One2many(
        "overtime.coefficient", "area_id", "Hệ số tăng ca"
    )
    minimum_allocation_hours = fields.Float(
        "Số giờ tính nghỉ bù tối thiểu",
        help="Số giờ tính nghỉ bù tối thiểu cho 2 loại CTKM + Khai trương",
    )
    active = fields.Boolean(string="Active", default=True, tracking=True)
    address = fields.Char("Địa chỉ")
    type = fields.Selection(
        [
            ("business", "Khối kinh doanh"),
            ("office", "Khối văn phòng"),
            ("inventory", "Kho"),
        ],
        string="Loại",
    )

    @api.model
    def get_infor_area_category(self):
        areas = self.sudo().search([])
        return [
            {
                "id": area.id,
                "name": area.name,
                "code": area.code,
                "address": area.address,
                "type": area.type,
            }
            for area in areas
        ]

    def toggle_active(self):
        for each in self:
            emp_count = self.env["hr.employee"].search_count(
                [
                    ("area_category_id", "=", each.id),
                    ("active", "=", True),
                ]
            )
            if each.active and emp_count > 0:
                raise ValidationError(
                    _(
                        "Không thể lưu trữ khu vực %s vì vẫn còn %s nhân viên đang hoạt động trong khu vực này."
                    )
                    % (each.name, emp_count)
                )
        return super().toggle_active()
