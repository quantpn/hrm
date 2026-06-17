from odoo import fields, models, api, _
from odoo.exceptions import UserError


class SvHealthInsurance(models.Model):
    _name = "sv.health.insurance"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Bảo hiểm sức khỏe"
    _sql_constraints = [
        (
            "check_adjust_dates",
            "CHECK (end_date >= start_date)",
            "Ngày điều chỉnh chưa hợp lệ: Ngày kết thúc phải lớn hơn hoặc bằng ngày bắt đầu.",
        ),
    ]

    name = fields.Char(string="Mã phiếu")
    insurance_name = fields.Char("Tên loại BH sức khỏe", required=True)
    employee_id = fields.Many2one("hr.employee", string="Tên nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    insurance_status = fields.Selection(
        [("join", "Đang tham gia"), ("not_join", "Chưa tham gia")],
        default="not_join",
        string="Tình trạng tham gia",
    )
    insurance_object = fields.Selection(
        [
            ("eligible", "Đủ điều kiện"),
            ("not_eligible", "Chưa đủ điều kiện"),
            ("voluntary", "Tự nguyện đóng"),
        ],
        string="Đối tượng tham gia",
    )
    package = fields.Integer(string="Gói tham gia")
    start_date = fields.Date("Thời gian bắt đầu", required=True)
    end_date = fields.Date("Thời gian kết thúc", required=True)
    relative_ids = fields.One2many(
        "health.insurance.relative", "health_insurance_id", "Người thân tham gia"
    )
    state = fields.Selection(
        [("open", "Đang chạy"), ("close", "Đóng")],
        default="open",
        string="Trạng thái phiếu",
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name"):
                seq = self.env["ir.sequence"].next_by_code("sv.social.health.sequence")
                if seq:
                    vals["name"] = seq
                else:
                    raise UserError(
                        _("Không thể tạo mã phiếu. Vui lòng kiểm tra sequence.")
                    )
        return super().create(vals_list)

    def close_all(self):
        for rec in self:
            if rec.state == "open":
                rec.state = "close"
