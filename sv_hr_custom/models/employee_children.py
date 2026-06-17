from odoo import fields, models


class EmployeeChildren(models.Model):
    _name = "employee.children"
    _order = "date desc"
    _inherit = ["mail.thread"]

    employee_id = fields.Many2one("hr.employee", "Nhân viên")
    name = fields.Char(string="Họ tên", tracking=True)
    date = fields.Date(string="Ngày sinh", tracking=True)
    gender = fields.Selection(
        [("male", "Nam"), ("female", "Nữ")],
        default="male",
        string="Giới tính",
        tracking=True,
    )
    birth_certificate_ids = fields.Many2many(
        "ir.attachment",
        "emp_child_birth_cer_file_rel",
        "authority_id",
        "attachment_id",
        string="GKS",
    )
