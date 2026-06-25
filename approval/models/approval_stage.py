from odoo import fields, api, models, _


class Stage(models.Model):
    _name = "approval.stage"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Approval Stage"
    _order = "id asc"

    _sql_constraints = [
        (
            "name_uniq",
            "unique (name,company_id)",
            _("Approval stage name already exist"),
        )
    ]

    company_id = fields.Many2one(
        "res.company",
        "Company",
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
    )
    name = fields.Char("Stage Name", required=True, tracking=True)
    description = fields.Char("Stage Description")
    no_of_author = fields.Integer(
        "No. of Authorizer", compute="compute_no_of_author", readonly=True, store=True
    )
    no_of_approve = fields.Integer(
        "No. of Approvals Required", required=True, tracking=True, defaut=1
    )
    no_of_reject = fields.Integer(
        "No. of Rejections Required", required=True, tracking=True, defaut=1
    )
    lines = fields.One2many("approval.stage.line", "master_id", "Details", copy=True)

    approval_stage_group_id = fields.Many2one(
        "approval.stage.group", string="Approval stage group"
    )

    @api.depends("lines")
    def compute_no_of_author(self):
        for r in self:
            r.no_of_author = len(r.lines)

    def copy(self, default=None):
        self.ensure_one()
        default = dict(default or {})
        default["name"] = self.name + " copy"
        return super().copy(default)


class StageLine(models.Model):
    _name = "approval.stage.line"
    _description = "Approval Stage Line"
    _order = "id asc"

    master_id = fields.Many2one("approval.stage", "Master ID")
    user_id = fields.Many2one("res.users", "Authorizer")
    department_id = fields.Many2one("hr.department", "Department")

    @api.depends("user_id")
    @api.onchange("user_id")
    def compute_department_id(self):
        for r in self:
            if r.user_id:
                employee_id = (
                    self.env["hr.employee"]
                    .sudo()
                    .search([("user_id", "=", r.user_id.id)], limit=1)
                )
                if employee_id:
                    r.department_id = employee_id.department_id.id
