from odoo import models, fields, api, tools
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)


class HelpdeskTicket(models.Model):
    _inherit = "helpdesk.ticket"
    _order = "create_date desc, priority desc, id desc"
    # _order = 'priority desc, id desc'

    employee_id = fields.Many2one(
        "hr.employee",
        string="Nhân viên",
        domain="[('work_status', '=', 'working')]",
        tracking=True,
    )
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    department_id = fields.Many2one(
        "hr.department", related="employee_id.department_id", string="Phòng ban/Khu vực"
    )
    group_id = fields.Many2one(
        "sv.employee.group", related="employee_id.group_id", string="Nhóm/Chi nhánh"
    )
    division_id = fields.Many2one(
        "sv.division", related="department_id.division_id", string="Khối"
    )
    job_id = fields.Many2one("hr.job", "Chức danh", related="employee_id.job_id")
    type = fields.Selection(
        [("feedback", "Góp ý"), ("propose", "Đề xuất")],
        string="Loại",
        default="feedback",
        tracking=True,
    )
    response = fields.Text(string="Phản hồi")
    ticket_attachment = fields.Many2many(
        "ir.attachment",
        "ticket_attachment_rel",
        "ticket_id",
        "attachment_id",
        "File đính kèm",
    )
    rate = fields.Selection(
        [
            ("zero_star", "0 sao"),
            ("one_star", "1 sao"),
            ("two_star", "2 sao"),
            ("three_star", "3 sao"),
            ("four_star", "4 sao"),
            ("five_star", "5 sao"),
        ],
        string="Đánh giá phản hồi",
        default="zero_star",
        tracking=True,
    )

    @api.onchange("tag_ids")
    def _onchange_tag_ids_set_priority(self):
        if self.tag_ids:
            last_tag = self.tag_ids[-1]
            if last_tag.priority:
                self.priority = last_tag.priority

    @api.model
    def get_list_helpdesk_ticket(self, **kwargs):
        """
        API mobile gọi để lấy danh sách góp ý, đề xuất.
        """
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        stage_code = kwargs.get("stage")
        rec_type = kwargs.get("type", "")
        domain = []
        if date_from:
            domain.append(("create_date", ">=", date_from))
        if date_to:
            domain.append(("create_date", "<=", date_to))
        if rec_type:
            domain.append(("type", "=", rec_type))
        if stage_code:
            domain.append(("stage_id.code", "=", stage_code))
        records = self.search(
            domain,
            offset=offset,
            limit=limit,
        )
        total_count = self.search_count(domain)
        result = []
        field_type = self.fields_get(["type"])["type"]
        type_dict = dict(field_type["selection"])
        for rec in records:
            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name,
                    "employee_code": rec.employee_id.employee_code,
                    "stage_id": rec.stage_id.id if rec.stage_id else 0,
                    "stage_name": rec.stage_id.name if rec.stage_id else "",
                    "stage_code": rec.stage_id.code if rec.stage_id else "",
                    "type": rec.type if rec.type else "",
                    "label_type": type_dict.get(rec.type, ""),
                    "create_date": rec.create_date,
                    "rate": rec.rate if rec.rate else "",
                }
            )
        return {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result,
        }

    @api.model
    def get_helpdesk_ticket_details(self, **kwargs):
        rec_id = kwargs.get("id", 0)
        if not rec_id:
            raise ValidationError("Thiếu ID đề xuất góp ý.")
        ticket = self.with_context(lang="vi_VN").browse(rec_id)
        if not ticket.exists():
            raise UserError(f"Không tìm thấy đề xuất góp ý với ID: {rec_id}.")
        result = []
        field_type = self.fields_get(["type"])["type"]
        type_dict = dict(field_type["selection"])
        attachments = ticket.ticket_attachment
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        result_files = []
        for att in attachments:
            result_files.append(
                {
                    "id": att.id,
                    "name": att.name,
                    "mimetype": att.mimetype,
                    "file_size": att.file_size,
                    "download_url": f"{base_url}/web/content/{att.id}",
                }
            )
        clean_description = (
            tools.html2plaintext(ticket.description) if ticket.description else ""
        )
        result.append(
            {
                "id": ticket.id,
                "name": ticket.name if ticket.name else "",
                "employee_id": ticket.employee_id.id,
                "employee_name": ticket.employee_id.name,
                "employee_code": ticket.employee_id.employee_code,
                "division_name": ticket.employee_id.division_id.name
                if ticket.employee_id.division_id
                else "",
                "department_name": ticket.employee_id.department_id.name
                if ticket.employee_id.department_id
                else "",
                "group_name": ticket.employee_id.group_id.name
                if ticket.employee_id.group_id
                else "",
                "job_name": ticket.employee_id.job_id.name
                if ticket.employee_id.job_id
                else "",
                "stage_id": ticket.stage_id.id if ticket.stage_id else 0,
                "stage_name": ticket.stage_id.name if ticket.stage_id else "",
                "stage_code": ticket.stage_id.code if ticket.stage_id else "",
                "team_id": ticket.team_id.id,
                "team_name": ticket.team_id.name,
                "rate": ticket.rate if ticket.rate else "",
                "priority": ticket.priority,
                "type": ticket.type if ticket.type else "",
                "label_type": type_dict.get(ticket.type, ""),
                "create_date": ticket.create_date,
                "description": clean_description,
                "response": ticket.response if ticket.response else "",
                "attachments": result_files,
            }
        )
        return {"records": result}

    @api.model
    def create_or_update_helpdesk_ticket(self, **kwargs):
        """
        API Mobile: tạo/cập nhật đề xuất góp ý
        """
        user_id = self._uid
        employee = self.env["hr.employee"].search([("user_id", "=", user_id)], limit=1)
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )
        vals = kwargs.copy()
        rec_id = vals.get("id", 0)
        if not rec_id or rec_id == 0:
            if "employee_id" not in vals:
                vals["employee_id"] = employee.id
            rec = self.create(vals)
        else:
            existing = self.browse(rec_id)
            if existing:
                if "employee_id" in vals:
                    vals.pop("employee_id")
                if "id" in vals:
                    vals.pop("id")
                existing.write(vals)
                rec = existing
            else:
                raise ValidationError(f"Không tồn tại đề xuất góp ý với ID {rec_id}.")

        return {
            "id": rec.id,
            "name": rec.name,
        }

    @api.model
    def attach_files(self, record_id, file_data_list):
        if not record_id or not file_data_list:
            return []
        record = self.browse(record_id)
        if not record.exists():
            raise UserError(
                f"Không tìm thấy bản ghi đề xuất góp ý với ID: {record_id}."
            )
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
                        "res_model": self._name,
                        "res_id": record.id,
                        "datas": base64_data,
                        "mimetype": mimetype,
                        "type": "binary",
                        "public": True,
                    }
                )
                new_attachment_ids.append(attachment.id)
            except Exception as e:
                _logger.error(f"Lỗi khi tạo attachment cho file {filename}: {e}")
        if new_attachment_ids:
            current_attachments = record.ticket_attachment.ids
            record.write(
                {
                    "ticket_attachment": [
                        (6, 0, current_attachments + new_attachment_ids)
                    ]
                }
            )
        return new_attachment_ids

    @api.model
    def delete_att_file(self, **kwargs):
        record_id = kwargs.get("id")
        attachment_id = kwargs.get("attachment_id")
        if not record_id or not attachment_id:
            return {"success": False, "message": "Thiếu record_id hoặc attachment_id"}
        record = self.browse(record_id)

        if not record.exists():
            return {
                "success": False,
                "message": f"Không tìm thấy đề xuất góp ý ID {record_id}",
            }
        attachment = self.env["ir.attachment"].sudo().browse(attachment_id)
        if not attachment.exists():
            return {"success": False, "message": "Không tìm thấy file cần xóa."}
        if attachment.id not in record.evidence_attachment.ids:
            return {
                "success": False,
                "message": "File không thuộc phiếu đề xuất góp ý này. Không thể xóa.",
            }
        try:
            attachment.unlink()
            return {
                "success": True,
                "message": f"Đã xóa file ID {attachment_id} thành công.",
            }
        except Exception as e:
            return {"success": False, "message": f"Lỗi khi xóa file: {str(e)}"}
