from odoo import fields, models


class ApproveProgress(models.Model):
    _inherit = "approval.progress"

    transfer_id = fields.Many2one("staff.transfer", "Tờ trình HCNS")
    plan_id = fields.Many2one("staffing.plan", "Định biên nhân sự")
    reward_id = fields.Many2one("reward.discipline", "Khen thưởng, kỷ luật")
    assessment_id = fields.Many2one("probationary.assessment", "Đánh giá thử việc (VP)")
    contract_extension_id = fields.Many2one(
        "contract.extension", "Đánh giá gia hạn hợp đồng"
    )
    letter_id = fields.Many2one("resignation.letter", "Đơn xin nghỉ việc")
    management_id = fields.Many2one(
        "probationary.management", "Đánh giá thử việc QLCN khối kinh doanh"
    )
    challenge_employee_id = fields.Many2one(
        "challenge.employee", "Đánh giá thử thách CBNV"
    )
    challenge_management_id = fields.Many2one(
        "challenge.management", "Đánh giá thử thách QLCN"
    )
    welfare_management_id = fields.Many2one(
        "welfare.management", "Quản lý chế độ phúc lợi"
    )
