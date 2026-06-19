import logging
from collections import defaultdict
from odoo.fields import Domain
from odoo import _, api, fields, models
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import UserError
from .approval import _BUTTON_FIELD_NAME, _current_approval_user_field
import contextlib


_logger = logging.getLogger(__name__)


class Template(models.Model):
    _name = "approval.template"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Approval Template"
    _order = "id asc"

    _sql_constraints = [
        (
            "name_uniq",
            "unique (name,company_id)",
            _("Approval template name already exist"),
        )
    ]

    company_id = fields.Many2one(
        "res.company",
        "Công ty",
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
    )
    name = fields.Char("Name", required=True, tracking=True)
    description = fields.Char("Description", tracking=True)
    model_id = fields.Many2one("ir.model", "Model", tracking=True, copy=False)
    model_name = fields.Char("Model Name", related="model_id.model", store=True)
    create_check = fields.Boolean("Create", default=True, tracking=True)
    create_condition = fields.Boolean("Create Conditions", tracking=True)
    create_domain = fields.Char("Create Domain", default="[]", tracking=True)
    edit_check = fields.Boolean("Edit", default=False, tracking=True)
    edit_condition = fields.Boolean("Edit Conditions", tracking=True)
    edit_domain = fields.Char("Edit Domain", default="[]", tracking=True)
    originators = fields.One2many(
        "approval.template.originator", "master_id", "Originators"
    )
    stages = fields.One2many("approval.template.stage", "master_id", "Stages")
    active = fields.Boolean("Active", default=True, copy=False, tracking=True)

    approval_template_group_id = fields.Many2one(
        "approval.template.group", string="Approval Template Group"
    )

    CRITICAL_FIELDS = ["model_id", "active", "create_check", "edit_check"]

    @api.constrains("model_id", "active")
    def generate_button_fields(self):
        """
        Mỗi model cần chức năng duyệt, tạo 1 field để compute ẩn/hiện nút duyệt trên thanh trạng thái
        Field này không lưu vào db, mà được compute ra dạng số nguyên
        """
        records = self.with_context(active_tests=False).search([])
        field_obj = self.env["ir.model.fields"]
        needed = []

        action_multi_approve = self.env["ir.actions.server"].search(
            [
                ("code", "=", "action = records.approval_multi_accept()"),
                ("binding_model_id", "=", records.model_id.ids),
            ]
        )

        # Tạo server action cho nút phê duyệt nhiều bản ghi
        # Bỏ qua các model đã có server action
        self.env.cr.execute(
            "SELECT DISTINCT model_id FROM approval_template WHERE active = TRUE AND model_id is not null"
        )
        distinct_records = self.env.cr.fetchall()
        distinct_record_ids = [x[0] for x in distinct_records]
        list_server_action_create = []
        if len(action_multi_approve) < len(distinct_record_ids):
            mapped_list_ids = action_multi_approve.mapped("binding_model_id").ids
            model_need_create_server_action = [
                item for item in distinct_record_ids if item not in mapped_list_ids
            ]

            for model_id in model_need_create_server_action:
                list_server_action_create.append(
                    {
                        "name": "Phê duyệt nhiều bản ghi",
                        "model_id": model_id,
                        "binding_model_id": model_id,
                        "binding_view_types": "list",
                        "type": "ir.actions.server",
                        "state": "code",
                        "code": """action = records.approval_multi_accept()""",
                    }
                )

        action_multi_reject = self.env["ir.actions.server"].search(
            [
                ("code", "=", "action = records.approval_multi_reject()"),
                ("binding_model_id", "in", records.model_id.ids),
            ]
        )
        if len(action_multi_reject) < len(distinct_records):
            mapped_list_ids = action_multi_reject.mapped("binding_model_id").ids
            model_need_create_server_action = [
                item for item in distinct_record_ids if item not in mapped_list_ids
            ]

            for model_id in model_need_create_server_action:
                list_server_action_create.append(
                    {
                        "name": "Từ chối nhiều bản ghi",
                        "model_id": model_id,
                        "binding_model_id": model_id,
                        "binding_view_types": "list",
                        "type": "ir.actions.server",
                        "state": "code",
                        "code": """action = records.approval_multi_reject()""",
                    }
                )
        self.env["ir.actions.server"].create(list_server_action_create)

        for r in records:
            Model = self.env.get(r.model_name)
            if Model is None or Model._name in needed:
                continue

            compute = f"""
approve_obj = self.env['approval.approve']
for record in self:
    record.update({{'{_BUTTON_FIELD_NAME}': approve_obj._compute_approval_btn(record)}})
            """

            if r.active:
                needed.append(r.model_name)
                if not hasattr(Model, _BUTTON_FIELD_NAME):
                    field_obj.create(
                        {
                            "name": _BUTTON_FIELD_NAME,
                            "model": r.model_name,
                            "model_id": r.model_id.id,
                            "field_description": "Approval button visibility",
                            "ttype": "integer",
                            "store": False,
                            "compute": compute,
                            # 'state': 'base',
                        }
                    )

                if _current_approval_user_field not in Model._fields:
                    # if field_db and not field_db.relation_table:
                    #     field_db.unlink()
                    field_obj.create(
                        {
                            "name": _current_approval_user_field,
                            "model": r.model_name,
                            "model_id": r.model_id.id,
                            "field_description": "Current approval user",
                            "ttype": "many2many",
                            "relation": "res.users",
                            "relation_table": "approval_{}_res_users_rel".format(
                                r.model_name.replace(".", "_")
                            ),
                            "column1": "{}_id".format(r.model_name.replace(".", "_")),
                            "column2": "user_id",
                            "store": True,
                            "copied": False,
                            # 'state': 'base',
                        }
                    )

            # Nếu tất cả template của 1 model bị inactive, xóa hết các bản ghi phê duyệt
            some_active = self.sudo().search_count(
                [("model_name", "=", r.model_name), ("active", "=", True)]
            )
            if not some_active:
                self._cr.execute(
                    "DELETE FROM approval_approve WHERE record LIKE %s",
                    (r.model_name + "%",),
                )

        generated_fields = field_obj.sudo().search(
            [
                ("name", "=", _BUTTON_FIELD_NAME),
                ("state", "=", "manual"),
            ]
        )
        for field in generated_fields:
            if field.model_id.model not in needed:
                field.unlink()

    def check_on_create(self, records):
        """
        Khi tạo bản ghi, check xem có cần chạy luồng phê duyệt không
        """
        # Lấy template 1 lần duy nhất cho model này bên ngoài vòng lặp
        # Odoo 19 tối ưu cache tốt hơn khi search ngoài vòng lặp
        template_id = (
            self.env["approval.template"]
            .sudo()
            .search(
                [("model_name", "=", self._name), ("create_check", "=", True)], limit=1
            )
        )

        if not template_id:
            return

        originator_user_ids = template_id.originators.mapped("user_id").ids

        for r in records:
            # Nếu không nằm trong list user bị hạn chế thì bỏ qua
            if r.create_uid.id not in originator_user_ids:
                continue

            # Check điều kiện bản ghi
            if template_id.create_condition and template_id.create_domain:
                domain = safe_eval(template_id.create_domain)
                # Dùng Domain.and_ theo chuẩn Odoo 19
                full_domain = Domain.and_([domain, [("id", "=", r.id)]])
                count = self.env[r._name].sudo().search_count(full_domain)
                if not count:
                    continue

            vals = {
                "record": f"{r._name},{r.id}",
                "action": "create",
                "pic_user_id": r.create_uid.id,
                "approval_template_id": template_id.id,
                "lines": [
                    (0, 0, {"stage_id": x.stage_id.id}) for x in template_id.stages
                ],
            }
            self.env["approval.approve"].create(vals)

    def check_on_write(self, records, vals, vals_old):
        """
        Khi sửa bản ghi, check xem có cần chạy luồng phê duyệt không
        """
        # Dùng self.env.context chuẩn v19
        if self.env.context.get("approval_ignore_write_check"):
            return

        model_id = (
            self.env["ir.model"].sudo().search([("model", "=", self._name)], limit=1)
        )
        if not model_id:
            return

        state_field = model_id.state_field or 'state'
        state_draft = model_id.state_draft
        state_cancel = model_id.state_cancel

        # Cache template để tránh search trong loop
        templates = (
            self.env["approval.template"]
            .sudo()
            .search(
                [
                    ("model_name", "=", self._name),
                ],
                order="create_date asc",
            )
        )

        for r in records:
            current_state = getattr(r, state_field)

            # Nếu trạng thái là dự thảo thì bỏ qua
            if state_draft == current_state:
                continue

            # Hủy phiếu thì không check tiếp logic nữa
            if current_state == state_cancel:
                self.env["approval.approve"].achieve_approval(r, unlink=True)
                continue

            _vals_old = vals_old.get(r.id, {})

            # Lấy tất cả luồng duyệt của bản ghi này
            approve_ids = (
                self.env["approval.approve"]
                .sudo()
                .search([("record", "=", f"{r._name},{r.id}")])
            )

            for template_id in templates:
                # Kiểm tra user thực hiện hành động (write_uid)
                if r.write_uid.id not in template_id.originators.mapped("user_id").ids:
                    continue

                # Nếu chưa có luồng duyệt và trạng thái đã chuyển khỏi nháp
                if not approve_ids and state_draft != current_state:
                    # Chặn nếu nhảy trạng thái trực tiếp từ Nháp mà chưa qua Create Approval
                    if template_id.create_check and state_draft == _vals_old.get(
                        state_field
                    ):
                        raise UserError(
                            _(
                                "Bạn cần gửi duyệt trước khi có thể thay đổi trạng thái bản ghi này"
                            )
                        )

                # Chặn sửa trạng thái nếu đang trong luồng duyệt chưa hoàn tất
                approval_todo = approve_ids.filtered(
                    lambda x: not x.done and not x.approved
                )
                if approval_todo and state_field in vals:
                    # Nếu trạng thái thay đổi so với giá trị cũ
                    if _vals_old.get(state_field) != current_state:
                        raise UserError(
                            _(
                                "Bản ghi cần được phê duyệt trước khi có thể thay đổi trạng thái"
                            )
                        )

                # Nếu các luồng phê duyệt đã được duyệt xong thì thôi
                if approve_ids and all(x.done and x.approved for x in approve_ids):
                    continue

                # Tránh tạo trùng luồng duyệt cho cùng 1 template
                already_has_this_template = approve_ids.filtered(
                    lambda x: x.approval_template_id == template_id
                )
                if already_has_this_template:
                    continue
                break  # Thoát loop template sau khi khớp 1 cái

    def check_on_unlink(self, model, ids):
        if not ids:
            return

        params = [f"{model},{i}" for i in ids]
        self._cr.execute(
            "delete from approval_approve where record in %s", [tuple(params)]
        )

    def _register_hook(self):

        def make_create():
            @api.model_create_multi
            def create(self, vals_list, **kw):
                # call original method
                records = create.origin(self, vals_list, **kw)
                self.env["approval.template"].check_on_create(records)
                return records.with_env(self.env)

            return create

        def make_write():
            def write(self, vals, **kw):
                records = self.filtered("id")
                # read old values before the update
                old_values = {
                    old_vals.pop("id"): old_vals
                    for old_vals in (records.read(list(vals)) if vals else [])
                }
                # call original method
                write.origin(self, vals, **kw)
                self.env["approval.template"].check_on_write(self, vals, old_values)
                return True

            return write

        def make_unlink():
            """Instanciate an unlink method that processes automation rules."""

            def unlink(self, **kwargs):
                _ids = [] + self.ids
                _model = "" + self._name
                # call original method
                res = unlink.origin(self, **kwargs)
                self.env["approval.template"].check_on_unlink(_model, _ids)
                return res

            return unlink

        def approval_submit(self):
            self.env["approval.approve"].approval_submit(self)
            return True

        def approval_accept(self):
            self.env["approval.approve"].approval_accept(self)
            return True

        def approval_multi_accept(self):
            try:
                # sửa logic chỉ trình duyệt khi ở draft
                model_config = (
                    self.env["ir.model"]
                    .sudo()
                    .search([("model", "=", self._name)], limit=1)
                )

                state_field = model_config.state_field
                state_draft = model_config.state_draft

                for rec in self:
                    # if not hasattr(rec, _BUTTON_FIELD_NAME) or getattr(rec, _BUTTON_FIELD_NAME) not in (1, 2):
                    #     # raise UserError('Không thể phê duyệt bản ghi %s với id = %s hãy kiểm tra lại' % (rec._name, str(rec.id)))
                    #     _logger.info('Không thể phê duyệt bản ghi %s với id = %s hãy kiểm tra lại' % (rec._name, str(rec.id)))
                    #     continue

                    if state_field and state_draft:
                        current_state = getattr(rec, state_field)
                        # CHỈ gọi approval_submit nếu bản ghi đang ở trạng thái Draft
                        if current_state == state_draft:
                            rec.approval_submit()
                    self.env["approval.approve"].approval_accept(rec)
            except Exception as e:
                raise UserError(
                    _('Không thể phê duyệt, hãy kiểm tra lại dữ liệu!"')
                ) from e

        def approval_reject(self):
            self.env["approval.approve"].approval_reject(self)
            return True

        def action_open_reject_wizard(self):
            self.ensure_one()
            # Tìm luồng duyệt đang hoạt động gắn với bản ghi này, nếu sai luồng duyệt sẽ báo k có quyền phê duyệt
            approve = (
                self.env["approval.approve"]
                .sudo()
                .search(
                    [("record", "=", f"{self._name},{self.id}")],
                    order="create_date desc",
                    limit=1,
                )
            )
            # ('approval_template_id', '=', approval_template_id.id),  ('done', '=', False)

            if not approve:
                raise UserError(
                    _(
                        "Không tìm thấy luồng phê duyệt nào đang hoạt động cho bản ghi này!"
                    )
                )

                # Trả về Action trực tiếp để Odoo mở Popup Wizard
            return {
                "name": _("Nhập lý do từ chối"),
                "type": "ir.actions.act_window",
                "res_model": "approval.reject.wizard",
                "view_mode": "form",
                "target": "new",
                "context": {
                    # ID của bản ghi approval.approve để chạy logic duyệt
                    "default_res_id": approve.id,
                    "default_res_model": "approval.approve",
                    # ID của phiếu gốc để ghi lý do từ chối
                    "default_origin_res_id": self.id,
                    "default_origin_res_model": self._name,
                    "approve_id": approve.id,
                },
            }

        def approval_multi_reject(self):
            for rec in self:
                # button_show_reject = getattr(rec, _BUTTON_FIELD_NAME)
                if not hasattr(rec, _BUTTON_FIELD_NAME) or getattr(
                    rec, _BUTTON_FIELD_NAME
                ) not in (1, 3):
                    _logger.info(
                        f"Không thể từ chối bản ghi {rec._name} với id = {str(rec.id)} hãy kiểm tra lại"
                    )
                    continue
                    # raise UserError('Không thể từ chối bản ghi %s với id = %s hãy kiểm tra lại' % (rec._name, str(rec.id)))
                self.env["approval.approve"].approval_reject(rec)
            # return True

        def approval_revert(self):
            self.env["approval.approve"].approval_revert(self)
            return True

        def approval_set_to_draft(self):
            self.env["approval.approve"].approval_set_to_draft(self)
            return True

        def approval_set_to_cancel(self):
            self.env["approval.approve"].approval_set_to_cancel(self)
            return True

        patched_models = defaultdict(set)

        def patch(model, name, method):
            """Patch method `name` on `model`, unless it has been patched already."""
            if model not in patched_models[name]:
                patched_models[name].add(model)
                ModelClass = model.env.registry[model._name]
                method.origin = getattr(ModelClass, name)
                setattr(ModelClass, name, method)

        # retrieve all actions, and patch their corresponding model
        for r in self.with_context({}).search([]):
            Model = self.env.get(r.model_name)

            # Do not crash if the model was uninstalled
            if Model is None:
                continue

            Model.__class__.approval_submit = approval_submit
            Model.__class__.approval_accept = approval_accept
            Model.__class__.approval_multi_accept = approval_multi_accept
            Model.__class__.approval_reject = approval_reject
            Model.__class__.action_open_reject_wizard = action_open_reject_wizard
            Model.__class__.approval_multi_reject = approval_multi_reject
            Model.__class__.approval_revert = approval_revert
            Model.__class__.approval_set_to_draft = approval_set_to_draft
            Model.__class__.approval_set_to_cancel = approval_set_to_cancel

            if False:
                patch(Model, "create", make_create())

            if True:
                patch(Model, "write", make_write())

            if True:
                patch(Model, "unlink", make_unlink())

    def _unregister_hook(self):
        """Remove the patches installed by _register_hook()"""
        NAMES = ["create", "write"]
        for Model in self.env.registry.values():
            for name in NAMES:
                with contextlib.suppress(AttributeError):
                    delattr(Model, name)

    @api.constrains("model_id")
    @api.onchange("model_id")
    def onchange_model_id(self):
        for r in self:
            if not r.model_id:
                r.model_name = False
            else:
                if not r.model_id.state_field:
                    raise UserError(
                        _(
                            'Chưa thiết lập tên cột xác định "Trạng thái" bản ghi cho đối tượng %s (%s)'
                        )
                        % (r.model_id.name, r.model_id.model)
                    )
                if not r.model_id.state_draft:
                    raise UserError(
                        _(
                            'Chưa thiết lập giá trị trạng thái "Dự thảo" cho đối tượng %s (%s)'
                        )
                        % (r.model_id.name, r.model_id.model)
                    )
                if not r.model_id.state_approval:
                    raise UserError(
                        _(
                            'Chưa thiết lập giá trị trạng thái "Chờ duyệt" cho đối tượng %s (%s)'
                        )
                        % (r.model_id.name, r.model_id.model)
                    )
                # if not r.model_id.state_approved:
                #     raise UserError(_('Chưa thiết lập giá trị trạng thái "Đã duyệt" cho đối tượng %s (%s)') % (
                #         r.model_id.name,
                #         r.model_id.model
                #     ))
                if not r.model_id.state_rejected:
                    raise UserError(
                        _(
                            'Chưa thiết lập giá trị trạng thái "Từ chối" cho đối tượng %s (%s)'
                        )
                        % (r.model_id.name, r.model_id.model)
                    )

    def copy(self, default=None):
        self.ensure_one()
        default = dict(default or {})
        default["name"] = self.name + " copy"
        return super().copy(default)

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        self._update_registry()
        return res

    def write(self, vals):
        res = super().write(vals)
        if set(vals).intersection(self.CRITICAL_FIELDS):
            self._update_registry()
        return res

    def unlink(self):
        res = super().unlink()
        self._update_registry()
        return res

    def _update_registry(self):
        """Update the registry after a modification"""
        if self.env.registry.ready and not self.env.context.get("import_file"):
            # re-install the model patches, and notify other workers
            self._unregister_hook()
            self._register_hook()
            self.env.registry.registry_invalidated = True


class TemplateOriginator(models.Model):
    _name = "approval.template.originator"
    _description = "Approval Template Originator"
    _order = "id asc"

    master_id = fields.Many2one("approval.template", "Master ID")
    user_id = fields.Many2one("res.users", "User")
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


class TemplateStage(models.Model):
    _name = "approval.template.stage"
    _description = "Approval Template Stage"
    _order = "id asc"

    master_id = fields.Many2one("approval.template", "Master ID")
    stage_id = fields.Many2one("approval.stage", "Stage")
    description = fields.Char("Description", related="stage_id.description")
    users = fields.Many2many(
        "res.users",
        "approval_template_stage_user_rel",
        "template_id",
        "user_id",
        "Stage Users",
        compute="onchange_stage_set_stage_users",
        store=True,
        readonly=True,
        copy=False,
    )

    @api.depends("stage_id", "stage_id.lines")
    def onchange_stage_set_stage_users(self):
        for r in self:
            r.users = [(6, 0, [x.user_id.id for x in r.stage_id.lines])]
