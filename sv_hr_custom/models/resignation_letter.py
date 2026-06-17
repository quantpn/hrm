from odoo import api, fields, models, _
from datetime import datetime, date, timedelta
import pytz
from docxtpl import DocxTemplate
import base64
import io
import os
import html
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)


class ResignationLetter(models.Model):
    _name = "resignation.letter"
    _description = "Đơn xin nghỉ việc"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "day_off desc, resignation_date desc, id desc"

    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    onboard_time = fields.Date(
        related="employee_id.onboard_time", string="Ngày vào làm"
    )
    department_id = fields.Many2one(
        "hr.department", "Phòng ban", related="employee_id.department_id"
    )
    branch_id = fields.Many2one(
        "res.company",
        "Chi nhánh",
        help="Chi nhánh hiện tại",
        related="department_id.branch_id",
    )
    group_id = fields.Many2one(related="employee_id.group_id", string="Chi nhánh/ Nhóm")
    division_id = fields.Many2one(
        "sv.division", "Khối", related="department_id.division_id"
    )
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    parent_id = fields.Many2one(
        "hr.employee", "Cấp trên quản lý", related="employee_id.parent_id"
    )
    departure_reason_id = fields.Many2one(
        "hr.departure.reason", string="Phân loại nghỉ việc", ondelete="restrict"
    )
    resignation_date = fields.Date(
        "Ngày nộp đơn nghỉ việc", default=fields.Date.today, required=True
    )
    day_off = fields.Date(
        "Ngày nghỉ việc chính thức", default=fields.Date.today, required=True
    )
    content = fields.Char("Lý do xin nghỉ")
    receiver = fields.Many2one("res.users", "Người nhận bàn giao")
    receiver_employee_id = fields.Many2one("hr.employee", "Người nhận bàn giao")
    information = fields.Char("Thông tin bàn giao")
    note = fields.Text("Ghi chú")
    state = fields.Selection(
        [
            ("draft", "Dự thảo"),
            ("waiting", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("refused", "Từ chối"),
            ("cancel", "Hủy"),
        ],
        default="draft",
        string="Trạng thái",
        required=True,
        copy=False,
        tracking=True,
    )
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "letter_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_letter_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    name = fields.Char("Mã", copy=False, readonly=True, default="New")
    attachment_file_ids = fields.Many2many(
        "ir.attachment",
        "resignation_letter_file_rel",
        "resignation_letter_id",
        "attachment_id",
        "File đính kèm",
    )
    contract_id = fields.Many2one(
        "hr.version",
        "Hợp đồng lao động",
        compute="compute_version",
        store=True,
        readonly=False,
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    @api.depends("employee_id")
    def compute_version(self):
        today = date.today()
        for rec in self:
            rec.contract_id = False
            if rec.employee_id:
                version = self.env["hr.version"].search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("contract_date_start", "<=", today),
                        "|",
                        ("contract_date_end", ">=", today),
                        ("contract_date_end", "=", False),
                    ],
                    limit=1,
                    order="contract_date_start desc",
                )
                rec.contract_id = version.id if version else False

    @api.constrains("employee_id", "state", "day_off")
    def _check_unique_active_resignation(self):
        for rec in self:
            if not rec.employee_id:
                continue

            domain_resignation = [
                ("id", "!=", rec.id),
                ("employee_id", "=", rec.employee_id.id),
                ("resignation_date", "=", rec.resignation_date),
            ]
            duplicate_resignation = self.search_count(domain_resignation)
            if duplicate_resignation:
                raise ValidationError(
                    _("Nhân viên %s đã có đơn nghỉ việc với ngày nộp đơn %s.")
                    % (rec.employee_id.name, rec.resignation_date.strftime("%d/%m/%Y"))
                )

            domain_day_off = [
                ("id", "!=", rec.id),
                ("employee_id", "=", rec.employee_id.id),
                ("day_off", "=", rec.day_off),
            ]
            duplicate_day_off = self.search_count(domain_day_off)
            if duplicate_day_off:
                raise ValidationError(
                    _(
                        "Nhân viên %s đã có đơn nghỉ việc với ngày nghỉ việc chính thức %s."
                    )
                    % (rec.employee_id.name, rec.day_off.strftime("%d/%m/%Y"))
                )

            if rec.state in ("draft", "waiting"):
                domain = [
                    ("id", "!=", rec.id),
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "in", ("draft", "waiting")),
                ]
                duplicate = self.search_count(domain)
                if duplicate:
                    raise ValidationError(
                        _(
                            "Nhân viên %s đã có đơn nghỉ việc ở trạng thái 'Dự thảo' hoặc 'Chờ duyệt'."
                        )
                        % rec.employee_id.name
                    )

            if rec.day_off < rec.employee_id.onboard_time:
                raise ValidationError(
                    _(
                        "Ngày nghỉ việc chính thức không được trước ngày vào làm việc của nhân viên %s."
                    )
                    % rec.employee_id.name
                )

    def _mark_employee_attachments_show_in_chatter(self):
        for rec in self:
            for attachment in rec.attachment_file_ids:
                if not attachment.res_model or not attachment.res_id:
                    attachment.write(
                        {
                            "res_model": rec._name,
                            "res_id": rec.id,
                        }
                    )

    @api.model_create_multi
    def create(self, vals_list):
        sequence_code = "resignation.letter.sequence"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"ĐXNV/{current_year}/0000"
        records = super().create(vals_list)
        records._mark_employee_attachments_show_in_chatter()
        return records

    @api.model
    def update_receiver_employee(self):
        """
        Tìm tất cả đơn xin nghỉ việc đang có và điền receiver_employee_id dựa vào receiver.
        """
        letters = self.search([])
        for letter in letters:
            if letter.receiver:
                employee = self.env["hr.employee"].search(
                    [("user_id", "=", letter.receiver.id)], limit=1
                )
                if employee:
                    letter.receiver_employee_id = employee.id

    def btn_cancel(self):
        self.write({"state": "cancel"})

    def btn_to_draft(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        today = datetime.now(tz).date()
        if self.day_off <= today:
            raise ValidationError(
                'Không thể chuyển về trạng thái "Nháp" khi ngày nghỉ việc đã đến hoặc đã qua!'
            )
        if self.contract_id:
            self.contract_id.terminate_contract_date = False
        self.state = "draft"

    def _cron_employee_quited(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        today = datetime.now(tz).date()
        letters = self.search([("state", "=", "approved"), ("day_off", "=", today)])
        for each in letters:
            each.employee_quited()

    def employee_quited(self):
        self.employee_id.work_date_ids.create(
            {
                "employee_id": self.employee_id.id,
                "day_off": self.day_off,
                "note": self.content,
            }
        )
        self.employee_id.work_status = "quited"
        self.employee_id.parent_id = False
        self.employee_id.coach_id = False

    def create_work_status_history(self):
        self.employee_id.day_off = self.day_off
        self.env["work.status.history"].create(
            {
                "employee_id": self.employee_id.id,
                "start_date": self.day_off,
                "new_work_status": "quited",
            }
        )

    def write(self, vals):
        res = super().write(vals)
        if "state" in vals and vals["state"] == "cancel" and self.state == "approved":
            raise ValidationError('Không được hủy phiếu "Đã phê duyệt"')

        if "state" in vals and vals["state"] == "approved":
            if self.contract_id:
                self.contract_id.terminate_contract_date = self.day_off
            if self.day_off <= date.today():
                self.employee_quited()
            self.create_work_status_history()

        self._mark_employee_attachments_show_in_chatter()
        return res

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancel") and not self.env.user.has_group(
                "base.group_system"
            ):
                raise ValidationError(
                    'Chỉ được xóa bản ghi ở trạng thái "Nháp" và "Hủy"!'
                )
        return super().unlink()

    def action_noti_emp_resignation_send(self):
        """Opens a wizard to compose an email, with relevant mail template loaded by default"""
        template = self.env.ref(
            "sv_hr_custom.resignation_letter_email_template", raise_if_not_found=False
        )
        lang = self.env.context.get("lang")
        ctx = {
            "default_model": "resignation.letter",
            "default_res_ids": self.ids,
            "default_composition_mode": "comment",
            "force_email": True,
            "model_description": self.with_context(lang=lang).display_name,
        }

        if template:
            ctx.update(
                {
                    "default_template_id": template.id,
                }
            )
            if template.lang:
                lang = template._render_lang(self.ids)[self.id]

        return {
            "type": "ir.actions.act_window",
            "view_mode": "form",
            "res_model": "mail.compose.message",
            "views": [(False, "form")],
            "view_id": False,
            "target": "new",
            "context": ctx,
        }

    def get_data_svn_contract(self):
        eff_end_date = self.day_off - timedelta(days=1)
        return {
            "employee_code": self.employee_id.employee_code or "",
            "day": f"{eff_end_date.day:02d}",
            "month": f"{eff_end_date.month:02d}",
            "year": eff_end_date.year,
            "employee": self.employee_id.name or "",
            "birthday": self.employee_id.birthday.strftime("%d/%m/%Y")
            if self.employee_id.birthday
            else "",
            "job_position": self.job_id.name if self.job_id else "",
            "department": self.department_id.name if self.department_id else "",
            "date_end": self.day_off.strftime("%d/%m/%Y") if self.day_off else "",
            "eff_end_date": eff_end_date.strftime("%d/%m/%Y") if self.day_off else "",
        }

    def action_print_end_contract(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "08_QD_nghi_viec.docx"
        )
        tpl = DocxTemplate(template_path)
        eff_end_date = self.day_off - timedelta(days=1)
        context = {
            "name": self.name or "",
            "employee_code": self.employee_id.employee_code or "",
            "day": f"{eff_end_date.day:02d}",
            "month": f"{eff_end_date.month:02d}",
            "year": eff_end_date.year,
            "employee_name": self.employee_id.name or "",
            "date_of_birth": self.employee_id.birthday.strftime("%d/%m/%Y")
            if self.employee_id.birthday
            else "",
            "identify": self.employee_id.identification_id or "",
            "title": self.job_id.name if self.job_id else "",
            "department_str": self.department_id.name if self.department_id else "",
            "effective_date": self.day_off.strftime("%d/%m/%Y") if self.day_off else "",
            "eff_end_date": eff_end_date.strftime("%d/%m/%Y") if self.day_off else "",
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }

        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_nghi_viec_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def print_decision(self):
        self.ensure_one()
        # end_contract_tpl = self.env.ref('sv_hr_custom.print_end_contract_action')
        # return end_contract_tpl.report_action(self)
        attachment_id = self.action_print_end_contract()
        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id}?download=true",
            "target": "new",
        }

    @api.model
    def create_or_update_resignation_letter(self, **kwargs):
        """
        API Mobile: tạo/cập nhật đơn xin nghỉ việc
        """
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        vals = kwargs.copy()
        rec_id = vals.get("id")
        try:
            if not rec_id or rec_id == 0:
                if "employee_id" not in vals:
                    vals["employee_id"] = employee.id
                rec = self.create(vals)
            else:
                existing = self.browse(rec_id)
                if existing:
                    if "id" in vals:
                        vals.pop("id")
                    # if existing.state not in ('draft', 'waiting'):
                    #     raise ValidationError("Chỉ có thể cập nhật đơn xin nghỉ việc ở trạng thái Dự thảo hoặc Chờ duyệt.")
                    existing.write(vals)
                    rec = existing
                else:
                    raise ValidationError(
                        f"Không tồn tại đơn xin nghỉ việc với ID {rec_id}."
                    )
        except Exception as exc:
            raise ValidationError(
                f"Lỗi khi tạo hoặc cập nhật đơn xin nghỉ việc. {exc}"
            ) from exc

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def get_resignation_letter(self, **kwargs):
        """
        API mobile gọi để lấy danh sách Đơn xin nghỉ việc.
        """
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        state = kwargs.get("state")
        approve_resignation_letter = kwargs.get("approve_resignation_letter", False)
        filter_employee_id = kwargs.get("employee_id")
        domain = []
        if not approve_resignation_letter:
            domain.append(("employee_id", "=", employee.id))
        else:
            visible_employee_ids = (
                self.env["hr.employee"].search([("id", "!=", employee.id)]).ids
            )
            domain.append(("employee_id", "in", visible_employee_ids))
            if filter_employee_id:
                domain.append(("employee_id", "=", int(filter_employee_id)))
        if date_from:
            domain.append(("day_off", ">=", date_from))
        if date_to:
            domain.append(("day_off", "<=", date_to))
        if state:
            domain.append(("state", "=", state))
        need_approval = kwargs.get("need_approval", False)
        if need_approval:
            domain.append(("x_current_approver_ids", "in", [user_id]))

        letters = self.search(domain, offset=offset, limit=limit, order="day_off desc")
        total_count = self.search_count(domain)
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        result = []
        for rec in letters.sudo():
            next_step_data = {}
            current_progress = rec.x_approval_progress_ids.filtered(
                lambda p: p.progress_check
            )
            if current_progress:
                progress = current_progress[0]
                template = progress.approval_template_id
                current_stage_id = progress.step_approval_id.id
                if template and template.stages:
                    target_stage = template.stages.filtered(
                        lambda s, curr_id=current_stage_id: s.stage_id.id == curr_id
                    )
                    if target_stage:
                        stage_config = target_stage[0]
                        next_step_data = {
                            "next_step_id": stage_config.stage_id.id or 0,
                            "next_step_name": stage_config.stage_id.name or "",
                            "next_description": stage_config.description or "",
                        }
            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name,
                    "employee_code": rec.employee_id.employee_code,
                    "departure_reason_id": rec.departure_reason_id.id
                    if rec.departure_reason_id
                    else 0,
                    "departure_reason_name": rec.departure_reason_id.name
                    if rec.departure_reason_id
                    else "",
                    "resignation_date": rec.resignation_date,
                    "day_off": rec.day_off,
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "contract_id": rec.contract_id.id if rec.contract_id else 0,
                    "contract_name": rec.contract_id.name if rec.contract_id else "",
                    "division_name": rec.employee_id.division_id.name
                    if rec.employee_id.division_id
                    else "",
                    "department_name": rec.employee_id.department_id.name
                    if rec.employee_id.department_id
                    else "",
                    "group_name": rec.employee_id.group_id.name
                    if rec.employee_id.group_id
                    else "",
                    "job_name": rec.employee_id.job_id.name
                    if rec.employee_id.job_id
                    else "",
                    "parent_name": rec.employee_id.parent_id.name
                    if rec.employee_id.parent_id
                    else "",
                    "content": rec.content if rec.content else "",
                    "receiver": rec.receiver.id if rec.receiver else 0,
                    "receiver_name": rec.receiver.name if rec.receiver else "",
                    "receiver_employee_id": rec.receiver_employee_id.id
                    if rec.receiver_employee_id
                    else 0,
                    "receiver_employee_name": rec.receiver_employee_id.name
                    if rec.receiver_employee_id
                    else "",
                    "information": rec.information if rec.information else "",
                    "note": rec.note if rec.note else "",
                    "next_step_data": next_step_data,
                }
            )
        return {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result,
        }

    @api.model
    def get_resignation_letter_approval_progress(self, **kwargs):
        """
        API Mobile: Lấy tiến trình phê duyệt của một bản ghi đơn xin nghỉ việc
        """
        letter_id = kwargs.get("id", 0)
        if not letter_id:
            return {"error": "Thiếu ID đơn xin nghỉ việc."}
        letter = self.browse(int(letter_id))
        if not letter.exists():
            return {"error": f"Không tìm thấy bản ghi với ID: {letter_id}"}
        approval_steps = []
        for progress in letter.x_approval_progress_ids:
            step_info = {
                "step_approval_id": progress.step_approval_id.id or 0,
                "step_approval_name": progress.step_approval_id.name or "",
                "approve_user_id": progress.approve_user_id.id or 0,
                "approval_user_name": progress.approve_user_id.name or "",
                "description": progress.description or "",
            }
            approval_steps.append(step_info)
        return {"next_step_data": {}, "approval_steps": approval_steps}

    @api.model
    def get_resignation_letter_details(self, **kwargs):
        letter_id = kwargs.get("id", 0)
        if not letter_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")
        letter = self.sudo().browse(letter_id)
        if not letter.exists():
            raise UserError(
                f"Không tìm thấy bản ghi đơn xin nghỉ việc với ID: {letter_id}."
            )
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        result = []
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        for rec in letter:
            attachments = rec.attachment_file_ids
            result_files = []
            for att in attachments:
                att.write({"public": True})
                result_files.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "download_url": f"{base_url}/web/content/{att.id}",
                        # "url": f"{base_url}/recheck/image/{att.id}",
                    }
                )
            buttons = []
            if rec.x_approval_btn in (4,):
                buttons.extend(["approval_submit", "btn_cancel"])
            if rec.x_approval_btn in (1, 2):
                buttons.append("approval_accept")
            if rec.x_approval_btn in (1, 3):
                buttons.append("approval_reject")
            if rec.x_approval_btn in (0,):
                buttons.append("btn_to_draft")

            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name,
                    "employee_code": rec.employee_id.employee_code,
                    "departure_reason_id": rec.departure_reason_id.id
                    if rec.departure_reason_id
                    else 0,
                    "departure_reason_name": rec.departure_reason_id.name
                    if rec.departure_reason_id
                    else "",
                    "resignation_date": rec.resignation_date,
                    "day_off": rec.day_off,
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "contract_id": rec.contract_id.id if rec.contract_id else 0,
                    "contract_name": rec.contract_id.name if rec.contract_id else "",
                    "division_name": rec.employee_id.division_id.name
                    if rec.employee_id.division_id
                    else "",
                    "department_name": rec.employee_id.department_id.name
                    if rec.employee_id.department_id
                    else "",
                    "group_name": rec.employee_id.group_id.name
                    if rec.employee_id.group_id
                    else "",
                    "job_name": rec.employee_id.job_id.name
                    if rec.employee_id.job_id
                    else "",
                    "parent_name": rec.employee_id.parent_id.name
                    if rec.employee_id.parent_id
                    else "",
                    "content": rec.content if rec.content else "",
                    "receiver": rec.receiver.id if rec.receiver else 0,
                    "receiver_name": rec.receiver.name if rec.receiver else "",
                    "receiver_employee_id": rec.receiver_employee_id.id
                    if rec.receiver_employee_id
                    else 0,
                    "receiver_employee_name": rec.receiver_employee_id.name
                    if rec.receiver_employee_id
                    else "",
                    "information": rec.information if rec.information else "",
                    "note": rec.note if rec.note else "",
                    "buttons": buttons,
                    "files": result_files,
                }
            )

        return {"records": result}

    @api.model
    def app_delete_resignation_letter(self, **kwargs):
        rec_id = kwargs.get("id", 0)
        if not rec_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")
        rec = self.browse(rec_id)
        if not rec.exists():
            raise UserError(f"Không tìm thấy đơn xin nghỉ việc với ID: {rec_id}.")
        try:
            rec.unlink()
        except Exception as e:
            raise ValidationError(
                f"Không thể xóa đơn xin nghỉ việc. Lỗi: {str(e)}"
            ) from e

        return {"status": "success", "message": "Xóa đơn xin nghỉ việc thành công."}

    @api.model
    def app_approval_submit(self, **kwargs):
        """
        API Mobile: Trình duyệt đơn xin nghỉ việc
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")

        letter = self.sudo().browse(rec_id)
        if not letter:
            raise ValidationError(f"Không tồn tại đơn xin nghỉ việc với ID {rec_id}.")
        if letter.state != "draft":
            raise ValidationError("Không thể Trình duyệt đơn này.")
        letter.approval_submit()
        self.env.invalidate_all()

        return {
            "id": letter.id,
            "state": letter.state,
            "name": letter.name,
        }

    @api.model
    def app_approval_accept(self, **kwargs):
        """
        API Mobile: Duyệt đơn xin nghỉ việc
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")

        letter = self.browse(rec_id)
        if not letter:
            raise ValidationError(f"Không tồn tại đơn xin nghỉ việc với ID {rec_id}.")
        if letter.state != "waiting":
            raise ValidationError("Không thể duyệt đơn này.")
        letter.approval_accept()
        self.env.invalidate_all()

        return {
            "id": letter.id,
            "state": letter.state,
            "name": letter.name,
        }

    @api.model
    def app_btn_to_draft(self, **kwargs):
        """
        API Mobile: Từ chối đơn xin nghỉ việc
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")
        letter = self.sudo().browse(rec_id)
        if not letter:
            raise ValidationError(f"Không tồn tại đơn xin nghỉ việc với ID {rec_id}.")
        letter.sudo().btn_to_draft()
        self.env.invalidate_all()

        return {
            "id": letter.id,
            "state": letter.state,
            "name": letter.name,
        }

    @api.model
    def app_btn_cancel(self, **kwargs):
        """
        API Mobile: Hủy đơn xin nghỉ việc
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")
        letter = self.sudo().browse(rec_id)
        if not letter:
            raise ValidationError(f"Không tồn tại đơn xin nghỉ việc với ID {rec_id}.")
        letter.sudo().btn_cancel()
        self.env.invalidate_all()

        return {
            "id": letter.id,
            "state": letter.state,
            "name": letter.name,
        }

    @api.model
    def app_approval_reject(self, **kwargs):
        """
        API Mobile: Từ chối đơn xin nghỉ việc
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID đơn xin nghỉ việc.")
        letter = self.sudo().browse(rec_id)
        if not letter:
            raise ValidationError(f"Không tồn tại đơn xin nghỉ việc với ID {rec_id}.")
        letter.sudo().approval_reject()
        self.env.invalidate_all()

        return {
            "id": letter.id,
            "state": letter.state,
            "name": letter.name,
        }

    @api.model
    def upload_attachment_file(self, letter_id, file_data_list):
        """
        API Mobile: Upload file đính kèm.
        :param file_data_list: danh sách file [{'name':..., 'datas':..., 'mimetype':...}]
        :return: list attachment IDs
        """
        if not letter_id:
            raise UserError("Thiếu ID đơn xin nghỉ việc.")
        if not file_data_list:
            raise UserError("Thiếu dữ liệu file.")

        record = self.browse(letter_id)
        attachment_model = self.env["ir.attachment"].sudo()
        new_attachment_ids = []

        for file_data in file_data_list:
            filename = file_data.get("name")
            base64_data = file_data.get("datas")
            mimetype = file_data.get("mimetype")
            if not filename or not base64_data:
                continue
            try:
                attachment = attachment_model.create(
                    {
                        "name": filename,
                        "res_model": "resignation.letter",
                        "res_id": record.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(
                    f"Lỗi khi đính kèm file cho đơn xin nghỉ việc {filename}: {e}"
                )

        if new_attachment_ids:
            record.write(
                {"attachment_file_ids": [(4, att_id) for att_id in new_attachment_ids]}
            )

        return new_attachment_ids

    @api.model
    def delete_attachment_file(self, **kwargs):
        """
        API Mobile: Xóa ảnh file đính kèm.
        """
        letter_id = kwargs.get("letter_id")
        attachment_id = kwargs.get("attachment_id")
        if not letter_id or not attachment_id:
            return {"success": False, "message": "Thiếu attachment_id hoặc letter_id."}
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        letter = self.browse(letter_id)
        if attachment.id not in letter.attachment_file_ids.ids:
            return {
                "success": False,
                "message": "File không thuộc danh sách file đính kèm của đơn xin nghỉ việc. Không thể xóa.",
            }

        try:
            letter.write({"attachment_file_ids": [(3, attachment.id)]})
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa file đính kèm ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}
