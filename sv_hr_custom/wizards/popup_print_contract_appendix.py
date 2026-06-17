from odoo import fields, models
import os
import io
import base64
from docxtpl import DocxTemplate
import html


class ContractAppendix(models.TransientModel):
    _name = "contract.appendix"

    staff_transfer_id = fields.Many2one("staff.transfer", required=True)
    type = fields.Selection(
        related="staff_transfer_id.type", string="Loại phụ lục", readonly=True
    )
    # trường này dùng cho điều chỉnh lương
    appendix_type = fields.Selection(
        [
            ("1", "Phụ lục HĐLĐ điều chỉnh mức đóng"),
            ("2", "Phụ lục HĐLĐ điều chỉnh chức danh và mức đóng"),
        ],
        string="Loại phụ lục hợp đồng",
    )
    # ('3', 'Phụ lục HĐLĐ điều chỉnh chức danh')
    template_type = fields.Selection(
        [
            ("1", "Phụ lục HĐLĐ điều chỉnh chức danh"),
        ],
        string="Loại phụ lục hợp đồng",
    )

    def action_print(self):
        self.ensure_one()
        return self.print_contract_appendix(
            self.staff_transfer_id, self.appendix_type, self.template_type
        )

    def print_contract_appendix(
        self, staff_transfer_id=None, appendix_type=None, template_type=None
    ):
        template_path = file_name = ""
        module_path = os.path.dirname(os.path.abspath(__file__))
        if self.type == "adjust_salary":
            if appendix_type == "1":
                template_path = os.path.join(
                    module_path, "..", "static", "template", "07_QD_muc_dong.docx"
                )
                file_name = f"Quyet_dinh_dieu_chinh_muc_dong_{staff_transfer_id.employee_id.name}.docx"
            elif appendix_type == "2":
                template_path = os.path.join(
                    module_path,
                    "..",
                    "static",
                    "template",
                    "06_QD_chuc_danh_va_muc_dong.docx",
                )
                file_name = f"Quyet_dinh_dieu_chinh_chuc_danh_va_muc_dong_{staff_transfer_id.employee_id.name}.docx"
        elif self.type == "adjust" and template_type == "1":
            # trường hợp template_type = '1'
            template_path = os.path.join(
                module_path,
                "..",
                "static",
                "template",
                "04_QD_dieu_chinh_chuc_danh.docx",
            )
            file_name = f"Quyet_dinh_dieu_chinh_chuc_danh_{staff_transfer_id.employee_id.name}.docx"
        tpl = DocxTemplate(template_path)
        employee_code = staff_transfer_id.employee_id.employee_code or ""
        parts = staff_transfer_id.name.split("/")
        appendix_name = "/".join(parts[1:3]) if len(parts) > 2 else ""
        contract_num = (
            staff_transfer_id.contract_id.name if staff_transfer_id.contract_id else ""
        )
        contract_date_start = (
            staff_transfer_id.contract_id.date_start.strftime("%d/%m/%Y")
            if staff_transfer_id.contract_id
            and staff_transfer_id.contract_id.date_start
            else ""
        )
        effective_date = self.staff_transfer_id.effective_date
        employee_name = staff_transfer_id.employee_id.name or ""
        gender_map = {"male": "Nam", "female": "Nữ", "other": "Khác"}
        gender = gender_map.get(staff_transfer_id.employee_id.gender, "")
        birthday = (
            staff_transfer_id.employee_id.birthday.strftime("%d/%m/%Y")
            if staff_transfer_id.employee_id.birthday
            else ""
        )
        identity_id = staff_transfer_id.employee_id.identification_id or ""
        date_provide = (
            staff_transfer_id.employee_id.date_provide.strftime("%d/%m/%Y")
            if staff_transfer_id.employee_id.date_provide
            else ""
        )
        area_provide = staff_transfer_id.employee_id.area_provide or ""
        place_of_birth = staff_transfer_id.employee_id.place_of_birth or ""
        address_now = staff_transfer_id.employee_id.address_now or ""
        phone = staff_transfer_id.employee_id.private_phone or ""
        email = staff_transfer_id.employee_id.work_email or ""
        job_name = staff_transfer_id.job_id.name if staff_transfer_id.job_id else ""
        currency = self.env.company.currency_id
        amount_in_words = currency.amount_to_text(self.staff_transfer_id.wage).replace(
            "Dong", "Đồng"
        )
        context = {
            "employee_code": employee_code,
            "appendix_name": appendix_name,
            "contract_num": contract_num,
            "contract_date_start": contract_date_start,
            "employee_name": employee_name,
            "gender": gender,
            "birthday": birthday,
            "identity_id": identity_id,
            "date_provide": date_provide,
            "area_provide": area_provide,
            "place_of_birth": place_of_birth,
            "address_now": address_now,
            "phone": phone,
            "email": email,
            "job_name": job_name,
            "wage": f"{self.staff_transfer_id.wage or 0.0:,.0f}".replace(",", "."),
            "wage_str": amount_in_words,
            "day": effective_date.day if effective_date else "",
            "month": effective_date.month if effective_date else "",
            "year": effective_date.year if effective_date else "",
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

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": "staff.transfer",
                "res_id": staff_transfer_id.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id.id}?download=true",
            "target": "new",
        }
