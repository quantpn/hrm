from odoo import fields, models


class ContractAdjustSalary(models.TransientModel):
    _name = "contract.adjust.salary"

    staff_transfer_id = fields.Many2one("staff.transfer", required=True)
    type = fields.Selection(
        related="staff_transfer_id.type", string="Loại phụ lục", readonly=True
    )
    print_type = fields.Selection(
        [
            ("1", "Quyết định điều chỉnh thu nhập"),
            ("2", "Quyết định điều chỉnh mức đóng BHXH"),
            ("3", "Quyết định áp dụng phụ cấp"),
        ],
        string="Loại quyết định",
        required=True,
        default="1",
    )

    def action_print(self):
        self.ensure_one()
        return self.print_contract_adjust_salary(self.print_type)

    def print_contract_adjust_salary(self, print_type):
        attachment_id = False
        if print_type == "1":
            attachment_id = self.staff_transfer_id.action_print_adjust_salary()
        elif print_type == "3":
            attachment_id = self.staff_transfer_id.action_print_allowance()
        else:
            attachment_id = (
                self.staff_transfer_id.action_print_social_ins_contribution()
            )

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id}?download=true",
            "target": "new",
        }
