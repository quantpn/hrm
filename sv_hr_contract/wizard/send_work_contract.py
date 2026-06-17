from odoo import models, fields
import mimetypes


class WorkContract(models.TransientModel):
    _name = "send.work.contract"
    _description = "Send Work Contract"

    upload_file = fields.Binary(string="Tải tệp", attachment=True)
    file_name = fields.Char(string="Tên tệp")
    contract_id = fields.Many2one("hr.version", readonly=True)

    def button_send_mail(self):
        email_template = self.env.ref("sv_hr_contract.contract_email_template")

        email_sent = email_template.send_mail(
            self.id,
            force_send=True,
            email_values={"email_to": self.employee_id.work_email},
        )

        if not email_sent:
            print("failed")
        else:
            print("success")

    def action_send_mail_contract(self):
        self.ensure_one()
        mail_template = self.env.ref("sv_hr_contract.contract_email_template")

        attachment = self.env["ir.attachment"].create(
            {
                "name": self.file_name,
                "datas": self.upload_file,
                "res_model": self._name,
                "res_id": self.contract_id.id,
                "mimetype": mimetypes.guess_type(self.file_name)[0]
                or "application/octet-stream",
            }
        )

        mail_template.send_mail(
            self.id,
            force_send=True,
            email_values={
                "attachment_ids": [(4, attachment.id)],
                "email_to": self.contract_id.employee_id.work_email,
            },
        )
