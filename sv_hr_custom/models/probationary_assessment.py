from odoo import api, fields, models, _, SUPERUSER_ID
from datetime import datetime, date, timedelta
from odoo.exceptions import ValidationError
from odoo.http import request
import uuid
from dateutil.relativedelta import relativedelta
from calendar import monthrange
from docxtpl import DocxTemplate
import base64
import io
import os
import html


class ProbationaryAssessment(models.Model):
    _name = "probationary.assessment"
    _description = "Đánh giá thử việc (VP)"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        "Số chứng từ", required=True, copy=False, readonly=True, default="New"
    )
    employee_id = fields.Many2one("hr.employee", "Nhân viên", required=True)
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    department_id = fields.Many2one(
        "hr.department", "Phòng ban", related="employee_id.department_id"
    )
    group_id = fields.Many2one(related="employee_id.group_id", string="Chi nhánh/ Nhóm")
    division_id = fields.Many2one(
        "sv.division", "Khối", related="department_id.division_id"
    )
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    parent_id = fields.Many2one(
        "hr.employee",
        "Quản lí trực tiêp",
        related="employee_id.parent_id",
    )
    content = fields.Char("Nội dung(Lý do)")
    date_start = fields.Date(
        "Ngày vào làm",
        help="Ngày bắt đầu của hợp đồng thử việc",
        compute="compute_contract",
        store=True,
        readonly=False,
    )
    date_end = fields.Date(
        "Ngày kết thúc thử việc",
        help="Ngày kết thúc của hợp đồng thử việc",
        compute="compute_contract",
        store=True,
        readonly=False,
    )
    new_date_start = fields.Date("Ngày bắt đầu", readonly=False)
    new_date_end = fields.Date(
        "Ngày kết thúc", compute="compute_new_date_end", store=True
    )
    result = fields.Selection(
        [("pass", "Đạt"), ("not_pass", "Không đạt")], default="pass", string="Kết quả"
    )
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
        tracking=True,
    )

    rules_hr = fields.Selection(
        [
            ("pass", "Đạt"),
            ("need_improvement", "Cần cải thiện"),
            ("not_pass", "Không đạt"),
        ],
        default="pass",
        string="Chấp hành nội quy",
        help="Ý thức chấp hành nội quy do HR đánh giá",
    )
    rules_hr_note = fields.Char("Ghi chú")
    morality_hr = fields.Selection(
        [
            ("pass", "Đạt"),
            ("need_improvement", "Cần cải thiện"),
            ("not_pass", "Không đạt"),
        ],
        default="pass",
        string="Tác phong, đạo đức",
        help="Tác phong, đạo đức do HR đánh giá",
    )
    morality_hr_note = fields.Char("Ghi chú")
    cooperate_hr = fields.Selection(
        [
            ("pass", "Đạt"),
            ("need_improvement", "Cần cải thiện"),
            ("not_pass", "Không đạt"),
        ],
        default="pass",
        string="Đào tạo hội nhập",
        help="Đào tạo hội nhập do HR đánh giá",
    )
    cooperate_hr_note = fields.Char("Ghi chú")

    reception = fields.Boolean("Tiếp nhận chính thức", default=False)
    social_insu = fields.Boolean("Tham gia BHXH", default=False)
    not_social_insu = fields.Boolean("Không tham gia BHXH", default=False)
    end_contract = fields.Boolean("Dừng thử việc", default=False)
    something_else = fields.Boolean("Khác", default=False)
    note = fields.Char(
        "Khác",
    )
    hr_comment = fields.Text("Nhận xét")
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "assessment_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_assessment_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    format_file = fields.Many2many(
        "ir.attachment",
        "format_file_rel",
        "format_file_id",
        "attachment_id",
        "Biểu mẫu đánh giá",
    )
    employee_file = fields.Many2many(
        "ir.attachment",
        "employee_file_rel",
        "employee_file_id",
        "attachment_id",
        "Nhân viên đánh giá",
    )
    employee_email = fields.Char("Email nhân viên", related="employee_id.work_email")
    manager_file = fields.Many2many(
        "ir.attachment",
        "manager_file_rel",
        "manager_file",
        "attachment_id",
        "Quản lý đánh giá",
    )
    manager_email = fields.Char("Email quản lý")
    token = fields.Char(string="Upload Token", readonly=True)
    employee_token = fields.Char(string="Employee Upload Token", readonly=True)
    manager_token = fields.Char(string="Manager Upload Token", readonly=True)
    time_contract = fields.Selection(
        [
            ("1", "30 ngày"),
            ("2", "60 ngày"),
            ("6", "6 tháng"),
            ("12", "12 tháng"),
            ("24", "24 tháng"),
            ("36", "36 tháng"),
            ("unlimit", "Không xác định thời hạn"),
        ],
        "Thời hạn hợp đồng",
        default="1",
    )
    contract_id = fields.Many2one(
        "hr.version",
        "Hợp đồng liên quan",
        compute="compute_contract",
        store=True,
        readonly=False,
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    @api.depends("employee_id")
    def compute_contract(self):
        today = fields.Date.today()
        for rec in self:
            contract = self.env["hr.version"].search(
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
            rec.contract_id = contract.id if contract else False
            rec.date_start = contract.date_start if contract else False
            rec.date_end = contract.date_end if contract else False

    @api.depends("date_start", "date_end")
    def compute_new_date_start(self):
        for rec in self:
            rec.new_date_start = False
            if rec.date_end and rec.reception:
                rec.new_date_start = rec.date_end + timedelta(days=1)

    @api.depends("new_date_start", "time_contract")
    def compute_new_date_end(self):
        for rec in self:
            rec.new_date_end = False
            if not rec.new_date_start or not rec.time_contract:
                continue
            if rec.time_contract == "unlimit":
                rec.new_date_end = False
                continue
            try:
                if rec.time_contract in ("1", "2"):
                    temp_date = (
                        rec.new_date_start
                        + relativedelta(days=int(rec.time_contract) * 30)
                        - timedelta(days=1)
                    )
                else:
                    temp_date = (
                        rec.new_date_start
                        + relativedelta(months=int(rec.time_contract))
                        - timedelta(days=1)
                    )
                last_day = monthrange(temp_date.year, temp_date.month)[1]
                rec.new_date_end = date(temp_date.year, temp_date.month, last_day)
            except (ValueError, TypeError):
                rec.new_date_end = False

    def _mark_employee_attachments_show_in_chatter(self):
        for rec in self:
            for attachment in rec.format_file:
                if not attachment.res_model or not attachment.res_id:
                    attachment.write(
                        {
                            "res_model": rec._name,
                            "res_id": rec.id,
                        }
                    )
            for attachment in rec.employee_file:
                if not attachment.res_model or not attachment.res_id:
                    attachment.write(
                        {
                            "res_model": rec._name,
                            "res_id": rec.id,
                        }
                    )
            for attachment in rec.manager_file:
                if not attachment.res_model or not attachment.res_id:
                    attachment.write(
                        {
                            "res_model": rec._name,
                            "res_id": rec.id,
                        }
                    )

    @api.model_create_multi
    def create(self, vals_list):
        sequence_code = "probationary.assessment.sequence"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"ĐGTV/{current_year}/0000"
        if not vals.get("employee_token", ""):
            vals["employee_token"] = str(uuid.uuid4())
        if not vals.get("manager_token", ""):
            vals["manager_token"] = str(uuid.uuid4())
        records = super().create(vals_list)
        records._mark_employee_attachments_show_in_chatter()
        return records

    def cancel(self):
        self.write({"state": "cancel"})

    def draft(self):
        self.write({"state": "draft"})

    def create_contract(self):
        self.ensure_one()
        return {
            "name": "Tạo Hợp Đồng",
            "type": "ir.actions.act_window",
            "res_model": "hr.version",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_employee_id": self.employee_id.id,
            },
        }

    def create_insurance(self):
        self.ensure_one()
        return {
            "name": "Tăng BHXH",
            "type": "ir.actions.act_window",
            "res_model": "sv.social.insurance",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_employee_id": self.employee_id.id,
            },
        }

    def send_mail(self):
        mail_server = self.env["ir.mail_server"].sudo().search([], limit=1)
        email_from = mail_server.smtp_user
        for record in self:
            employee_upload_link = f"{request.httprequest.host_url}assessment/upload/{record.employee_token}"
            manager_upload_link = f"{request.httprequest.host_url}assessment/upload/{record.manager_token}"
            upload_link = employee_upload_link
            template = self.env.ref(
                "sv_hr_custom.probationary_assessment_email_template"
            )
            attachment_ids = [record.format_file.id] if record.format_file else []
            email_to = record.employee_id.work_email
            record_sudo = record.sudo()
            if record.employee_file:
                upload_link = manager_upload_link
                if record.manager_file:
                    raise ValidationError(
                        "Nhân viên và quản lý đều đã gửi file đánh giá rồi!"
                    )
                email_to = record.manager_email
                if not email_to:
                    raise ValidationError("Thiếu email quản lý trực tiếp!")
                template = self.env.ref(
                    "sv_hr_custom.probationary_assessment_email_template_manager"
                )
                attachment_ids = (
                    [record.employee_file.id] if record.employee_file else []
                )

            ctx = {
                "upload_link": upload_link,
                "employee_name": record.employee_id.name or "",
                "employee_code": record.employee_id.employee_code or "",
                "job_title": record.job_id.name if record.job_id else "",
                "department": record.department_id.name if record.department_id else "",
                "date_end": record.date_end.strftime("%d/%m/%Y")
                if record.date_end
                else "",
                "manager_name": record_sudo.parent_id.name
                if record_sudo.parent_id
                else "",
                "manager_job_title": record_sudo.parent_id.job_id.name
                if record_sudo.parent_id and record_sudo.parent_id.job_id
                else "",
                "email_to": email_to,
            }

            template.with_context(**ctx).send_mail(
                record.id,
                force_send=True,
                email_values={
                    "email_from": email_from,
                    "email_to": email_to,
                    "attachment_ids": [(4, att_id) for att_id in attachment_ids],
                },
            )

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Đã thực hiện gửi mail",
                "message": "Đã thực hiện gửi mail",
                "sticky": False,
                "type": "success",
            },
        }

    def _notify_manager_employee_files(self):
        """Gửi noti khi nhân viên upload file đánh giá"""
        for rec in self:
            message = _(
                "Nhân viên đã gửi file đánh giá thử việc VP ở số chứng từ %s"
            ) % (rec.name)
            rec_sudo = rec.sudo()
            partner_ids = []
            if rec_sudo.employee_id.parent_id.user_id:
                partner_ids.append(rec_sudo.employee_id.parent_id.user_id.partner_id.id)
            if rec_sudo.employee_id.coach_id.user_id:
                partner_ids.append(rec_sudo.employee_id.coach_id.user_id.partner_id.id)
            if rec_sudo.create_uid:
                partner_ids.append(rec_sudo.create_uid.partner_id.id)

            partner_ids = list(set(partner_ids))
            odoobot_id = self.env.ref("base.partner_root").id
            rec.sudo().message_subscribe(partner_ids=partner_ids)
            for partner in partner_ids:
                channel_id = (
                    self.env["discuss.channel"]
                    .with_user(SUPERUSER_ID)
                    .channel_get(partners_to=[partner])
                )
                channel_id.message_post(body=message, author_id=odoobot_id)

    def write(self, vals):
        res = super().write(vals)
        self._mark_employee_attachments_show_in_chatter()
        if "employee_file" in vals and self.employee_file:
            self._notify_manager_employee_files()
            # --- Bổ sung: Ghi lại hành động lên Chatter ---
            current_time_str = (fields.Datetime.now() + timedelta(hours=7)).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            message = _(
                "Nhân viên **%s** đã hoàn thành việc upload file đánh giá gia hạn hợp đồng vào lúc: **%s**."
            ) % (self.employee_id.name, current_time_str)
            self.message_post(body=message, subtype_xmlid="mail.mt_note")

        if "manager_file" in vals and self.manager_file:
            current_time_str = (fields.Datetime.now() + timedelta(hours=7)).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            message = _(
                "Quản lý đã hoàn thành việc upload file đánh giá gia hạn hợp đồng vào lúc: **%s**."
            ) % (current_time_str)
            self.message_post(body=message, subtype_xmlid="mail.mt_note")

        return res

    @api.depends("date_start", "time_contract")
    def compute_date_end(self):
        for rec in self:
            rec.date_end = False
            if not rec.date_start or not rec.time_contract:
                continue
            if rec.time_contract == "unlimit":
                rec.date_end = False
                continue
            try:
                if rec.time_contract in ("1", "2"):
                    temp_date = rec.date_start + relativedelta(
                        days=int(rec.time_contract) * 30
                    )
                else:
                    temp_date = rec.date_start + relativedelta(
                        months=int(rec.time_contract)
                    )
                last_day = monthrange(temp_date.year, temp_date.month)[1]
                rec.date_end = date(temp_date.year, temp_date.month, last_day)
            except (ValueError, TypeError):
                rec.date_end = False

    def action_print_acceptance(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "QD_tiep_nhan_chinh_thuc.docx"
        )
        tpl = DocxTemplate(template_path)
        current_title = self.job_id.name if self.job_id else ""
        current_level_str = ""
        if self.employee_id.job_title_id and self.employee_id.job_title_id.level_id:
            current_level_str = f"{self.employee_id.job_title_id.level_id.code}"
        current_department_str = ""
        if self.employee_id.department_id:
            current_department_str = f"{self.employee_id.department_id.name}"
        current_group_str = ""
        if self.employee_id.group_id:
            current_group_str = f"{self.employee_id.group_id.name}"

        eff_date = self.new_date_start if self.new_date_start else date.today()
        effective_date_obj = (
            self.date_end + timedelta(days=1) if self.date_end else date.today()
        )
        effective_date_str = effective_date_obj.strftime("%d/%m/%Y")
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "current_level": current_level_str,
            "name": self.name,
            "day": eff_date.day,
            "month": eff_date.month,
            "year": eff_date.year,
            "effective_date": effective_date_str,
            "current_department_str": current_department_str,
            "current_group_str": current_group_str,
            # 'allowance': "{:,.0f}".format(self.suggested_allowance),
            "wage": f"{self.contract_id.wage:,.0f}" if self.contract_id else "0",
            "performance_salary": f"{self.contract_id.performance_salary:,.0f}"
            if self.contract_id
            else "0",
            "shift_meal_allowance": f"{self.contract_id.shift_meal_allowance:,.0f}"
            if self.contract_id
            else "0",
            "fuel_allowance": f"{self.contract_id.fuel_allowance:,.0f}"
            if self.contract_id
            else "0",
            "phone_allowance": f"{self.contract_id.phone_allowance:,.0f}"
            if self.contract_id
            else "0",
            "travel_allowance": f"{self.contract_id.travel_allowance:,.0f}"
            if self.contract_id
            else "0",
            "performance_bonus": f"{self.contract_id.performance_bonus:,.0f}"
            if self.contract_id
            else "0",
            "negotiable_income": f"{self.contract_id.negotiable_income:,.0f}"
            if self.contract_id
            else "0",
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
        file_name = f"QD_tiep_nhan_chinh_thuc_{self.employee_id.name}.docx"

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
        return {
            "name": "Quyết định tiếp nhận chính thức",
            "type": "ir.actions.act_window",
            "context": {
                "default_probationary_assessment_id": self.id,
            },
            "res_model": "probationary.assessment.wizard",
            "view_mode": "form",
            "target": "new",
        }
