from odoo import api, fields, models, _, SUPERUSER_ID
from datetime import datetime, timedelta

from odoo.exceptions import ValidationError
from odoo.http import request
import uuid


class ChallengeManagement(models.Model):
    _name = "challenge.management"
    _description = "Đánh giá thử thách QLCN"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start_date desc, end_date desc, id desc"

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
    branch_id = fields.Many2one(
        "res.company",
        "Chi nhánh",
        help="Chi nhánh hiện tại",
        related="department_id.branch_id",
    )
    division_id = fields.Many2one(
        "sv.division", "Khối", related="department_id.division_id"
    )
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    parent_id = fields.Many2one(
        "hr.employee", "Cấp trên quản lý", related="employee_id.parent_id"
    )
    content = fields.Char("Nội dung(Lý do)")
    end_date = fields.Date(
        "Ngày kết thúc thử thách",
        default=fields.Date.today,
    )
    score = fields.Integer("Điểm số")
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
    management_line_ids = fields.One2many(
        "challenge.management.line", "challenge_management_id", "Kế hoạch thử thách"
    )

    x_approval_progress_ids = fields.One2many(
        "approval.progress",
        "challenge_management_id",
        "Tiến trình phê duyệt",
        copy=False,
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_challenge_management_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    format_file = fields.Many2many(
        "ir.attachment",
        "challenge_management_format_file_rel",
        "format_file_id",
        "attachment_id",
        "Biểu mẫu đánh giá",
    )
    employee_file = fields.Many2many(
        "ir.attachment",
        "challenge_management_employee_file_rel",
        "employee_file_id",
        "attachment_id",
        "Nhân viên đánh giá",
    )
    employee_email = fields.Char("Email nhân viên", related="employee_id.work_email")
    manager_file = fields.Many2many(
        "ir.attachment",
        "challenge_management_manager_file_rel",
        "manager_file",
        "attachment_id",
        "Quản lý đánh giá",
    )
    manager_email = fields.Char("Email quản lý")
    token = fields.Char(string="Upload Token", readonly=True)
    employee_token = fields.Char(string="Employee Upload Token", readonly=True)
    manager_token = fields.Char(string="Manager Upload Token", readonly=True)
    employee_propose = fields.Text("Đề xuất của CBNV")
    division_result = fields.Selection(
        [
            ("pass", "Tiếp nhận chính thức"),
            ("trial", "thử thách thêm"),
            ("not_pass", "Chấm dứt thử thách"),
        ],
        default="pass",
        string="Đề xuất",
    )
    trial_month = fields.Integer("Tháng")
    trial_start = fields.Date("Từ ngày")
    trial_end = fields.Date("Đến ngày")
    division_comment = fields.Text("Nhận xét")
    division_date = fields.Date("Ngày")
    hr_comment = fields.Text("Nhận xét")
    hr_date = fields.Date("Ngày")
    ceo_date = fields.Date("Ngày")
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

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
        sequence_code = "challenge.management.sequence"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"ĐGTTQLCN/{current_year}/0000"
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

    def send_mail(self):
        mail_server = self.env["ir.mail_server"].sudo().search([], limit=1)
        email_from = mail_server.smtp_user
        for record in self:
            employee_upload_link = f"{request.httprequest.host_url}challenge_management/upload/{record.employee_token}"
            manager_upload_link = f"{request.httprequest.host_url}challenge_management/upload/{record.manager_token}"
            upload_link = employee_upload_link

            template = self.env.ref("sv_hr_custom.challenge_management_email_template")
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
                    "sv_hr_custom.challenge_management_email_template_manager"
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
                "end_date": record.end_date.strftime("%d/%m/%Y")
                if record.end_date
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
        return None

    def _notify_manager_employee_files(self):
        """Gửi noti khi nhân viên upload file đánh giá"""
        for rec in self:
            message = _(
                "Nhân viên đã gửi file Đánh giá thử thách QLCN ở số chứng từ %s"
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
        if "state" in vals and vals["state"] == "cancel" and self.state == "approved":
            raise ValidationError('Không được hủy phiếu "Đã phê duyệt"')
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

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancel"):
                raise ValidationError(
                    'Chỉ được xóa bản ghi ở trạng thái "Nháp" và "Hủy"!'
                )
        return super().unlink()
