from odoo import api, fields, models, _, SUPERUSER_ID
from datetime import datetime, timedelta, date
from odoo.exceptions import ValidationError
from odoo.http import request
import uuid
from dateutil.relativedelta import relativedelta
from calendar import monthrange


class ContractExtension(models.Model):
    _name = "contract.extension"
    _description = "Đánh giá gia hạn hợp đồng"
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
    start_date = fields.Date("Ngày vào làm", related="employee_id.onboard_time")
    group_id = fields.Many2one(related="employee_id.group_id", string="Chi nhánh/ Nhóm")
    division_id = fields.Many2one(
        "sv.division", "Khối", related="department_id.division_id"
    )
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    parent_id = fields.Many2one(
        "hr.employee", "Cấp trên quản lý", related="employee_id.parent_id"
    )
    contract_id = fields.Many2one(
        "hr.version", "Hợp đồng", compute="compute_contract", store=True, readonly=False
    )
    contract_date = fields.Date(
        "Ngày kết thúc hợp đồng", related="contract_id.date_end", store=True
    )
    date_start = fields.Date("Ngày bắt đầu", compute="compute_date_start", store=True)
    date_end = fields.Date("Ngày kết thúc", compute="compute_date_end", store=True)
    content = fields.Char("Nội dung(Lý do)")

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
    )

    hr_comment = fields.Text("Tuân thủ kỷ luật lao động")
    hr_note = fields.Text("Nhận xét chung và đề xuất của HCNS")
    sign_contract = fields.Boolean("Gia hạn hợp đồng", default=False)
    end_contract = fields.Boolean("Chấm dứt hợp đồng", default=False)
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "contract_extension_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_contract_extension_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    format_file = fields.Many2many(
        "ir.attachment",
        "contract_format_file_rel",
        "format_file_id",
        "attachment_id",
        "Biểu mẫu đánh giá",
    )
    employee_file = fields.Many2many(
        "ir.attachment",
        "contract_employee_file_rel",
        "employee_file_id",
        "attachment_id",
        "Nhân viên đánh giá",
    )
    employee_email = fields.Char("Email nhân viên", related="employee_id.work_email")
    manager_file = fields.Many2many(
        "ir.attachment",
        "contract_manager_file_rel",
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
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    @api.depends("contract_date")
    def compute_date_start(self):
        for rec in self:
            rec.date_start = False
            if rec.contract_date:
                rec.date_start = rec.contract_date + timedelta(days=1)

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
                    temp_date = (
                        rec.date_start
                        + relativedelta(days=int(rec.time_contract) * 30)
                        - timedelta(days=1)
                    )
                else:
                    temp_date = (
                        rec.date_start
                        + relativedelta(months=int(rec.time_contract))
                        - timedelta(days=1)
                    )
                last_day = monthrange(temp_date.year, temp_date.month)[1]
                rec.date_end = date(temp_date.year, temp_date.month, last_day)
            except (ValueError, TypeError):
                rec.date_end = False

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
        sequence_code = "contract.extension.sequence"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"GHHĐ/{current_year}/0000"
        if not vals.get("employee_token", ""):
            vals["employee_token"] = str(uuid.uuid4())
        if not vals.get("manager_token", ""):
            vals["manager_token"] = str(uuid.uuid4())
        records = super().create(vals_list)
        records._mark_employee_attachments_show_in_chatter()
        return records

    @api.depends("employee_id")
    def compute_contract(self):
        """Tìm version đang active của nhân viên (chứa ngày hiện tại)"""
        today = date.today()
        for rec in self:
            if rec.employee_id:
                # Tìm version có date_start <= hôm nay và (date_end >= hôm nay hoặc date_end là False)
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
            else:
                rec.contract_id = False

    def cancel(self):
        self.write({"state": "cancel"})

    def draft(self):
        self.write({"state": "draft"})

    def send_mail(self):
        mail_server = self.env["ir.mail_server"].sudo().search([], limit=1)
        email_from = mail_server.smtp_user
        for record in self:
            # upload_link = f"{request.httprequest.host_url}contract/upload/{record.token}"
            employee_upload_link = (
                f"{request.httprequest.host_url}contract/upload/{record.employee_token}"
            )
            manager_upload_link = (
                f"{request.httprequest.host_url}contract/upload/{record.manager_token}"
            )
            upload_link = employee_upload_link

            template = self.env.ref("sv_hr_custom.contract_extension_email_template")
            attachment_ids = [record.format_file.id] if record.format_file else []
            email_to = record.employee_id.work_email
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
                    "sv_hr_custom.contract_extension_email_template_manager"
                )
                attachment_ids = (
                    [record.employee_file.id] if record.employee_file else []
                )
            record_sudo = record.sudo()
            ctx = {
                "upload_link": upload_link,
                "employee_name": record.employee_id.name or "",
                "employee_code": record.employee_id.employee_code or "",
                "job_title": record.job_id.name if record.job_id else "",
                "department": record.department_id.name if record.department_id else "",
                "contract_end_date": record.contract_date.strftime("%d/%m/%Y")
                if record.contract_date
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

    def action_create_contract(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Hợp đồng"),
            "res_model": "hr.version",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_employee_id": self.employee_id.id
                if self.employee_id
                else False,
            },
        }

    def _notify_manager_employee_files(self):
        """Gửi noti khi nhân viên upload file đánh giá"""
        for rec in self:
            message = _(
                "Nhân viên đã gửi file đánh giá gia hạn hợp đồng ở số chứng từ %s"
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
