from odoo import fields, models
from odoo.exceptions import UserError


class ApprovalReplace(models.TransientModel):
    _name = "wizard.approval.replace"
    _description = "Trình thay thế người duyệt"

    user_original_id = fields.Many2one("res.users", "Người cần thay thế")
    user_new_id = fields.Many2one("res.users", "Người thay thế")

    def action_apply(self):
        self.ensure_one()
        # Tìm các cây phê duyệt có gán nguười cần thay
        templates = []
        originators = (
            self.env["approval.template.originator"]
            .sudo()
            .search(
                [
                    ("user_id", "=", self.user_original_id.id),
                ]
            )
        )
        if originators:
            templates += originators.mapped("master_id").ids
        stage_lines = (
            self.env["approval.stage.line"]
            .sudo()
            .search(
                [
                    ("user_id", "=", self.user_original_id.id),
                ]
            )
        )
        if stage_lines:
            stages = stage_lines.mapped("master_id")
            _templates = (
                self.env["approval.template"]
                .sudo()
                .search([("stages", "in", stages.ids)])
            )
            templates += _templates.ids

        # Tìm các phiếu duyệt chưa hoàn thành
        if templates:
            todo_approvals = (
                self.env["approval.approve"]
                .sudo()
                .search(
                    [
                        ("approval_template_id", "in", templates),
                        ("done", "!=", True),
                    ]
                )
            )

            if todo_approvals:
                raise UserError(
                    "Một số template phê duyệt đang trong luồng duyệt, cần hoàn thành luồng duyệt trước khi thực hiện thao tác này\n{}".format(
                        "\n".join(
                            [
                                x.name
                                for x in todo_approvals.mapped("approval_template_id")
                            ]
                        )
                    )
                )

        # Thay thế user
        sql = """
        update approval_template_originator set user_id = %s where user_id = %s;
        update approval_stage_line set user_id = %s where user_id = %s;
        """
        self._cr.execute(
            sql,
            [
                self.user_new_id.id,
                self.user_original_id.id,
                self.user_new_id.id,
                self.user_original_id.id,
            ],
        )


class ApprovalAdd(models.TransientModel):
    _name = "wizard.approval.add"
    _description = "Trình thêm người duyệt"

    user_original_id = fields.Many2one("res.users", "Người cần tìm")
    user_new_id = fields.Many2one("res.users", "Người cần thêm")

    def action_apply(self):
        self.ensure_one()

        originators = (
            self.env["approval.template.originator"]
            .sudo()
            .search(
                [
                    ("user_id", "=", self.user_original_id.id),
                ]
            )
        )
        if not originators:
            return

        templates = originators.mapped("master_id")
        new_uid = self.user_new_id.id
        for t in templates:
            if new_uid in t.originators.mapped("user_id").ids:
                continue

            t.write(
                {
                    "originators": [
                        (
                            0,
                            0,
                            {
                                "user_id": new_uid,
                            },
                        )
                    ]
                }
            )
