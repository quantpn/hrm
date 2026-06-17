from odoo import http
from odoo.http import request
import base64


class AssessmentUploadController(http.Controller):
    @http.route(
        "/assessment/upload/<string:token>", type="http", auth="public", website=True
    )
    def assessment_upload_form(self, token):
        rec = (
            request.env["probationary.assessment"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists():
            return "Bản ghi không tồn tại"
        return request.render(
            "sv_hr_custom.upload_assessment_template", {"record": rec, "token": token}
        )

    @http.route(
        "/assessment/upload/submit",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=False,
    )
    def assessment_upload_submit(self, **post):
        token = post.get("token")
        file = post.get("file")
        rec = (
            request.env["probationary.assessment"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists() or not file:
            return "Tải lên thất bại. Vui lòng thử lại."
        if rec.state not in ["draft", "waiting"]:
            return "Trạng thái hiện tại không cho phép tải lên file."
        is_employee_upload = rec.employee_token == token

        file_content = file.read()
        file_base64 = base64.b64encode(file_content)

        attachment = (
            request.env["ir.attachment"]
            .sudo()
            .create(
                {
                    "name": file.filename,
                    "datas": file_base64.decode(),  # chuyển bytes -> str
                    "res_model": "probationary.assessment",
                    "res_id": rec.id,
                    "mimetype": file.content_type,
                }
            )
        )

        if is_employee_upload:
            rec.sudo().write({"employee_file": [(6, 0, [attachment.id])]})
        else:
            rec.sudo().write({"manager_file": [(6, 0, [attachment.id])]})

        return request.render("sv_hr_custom.upload_thank_you_template")

    @http.route(
        "/contract/upload/<string:token>", type="http", auth="public", website=True
    )
    def upload_form(self, token):
        rec = (
            request.env["contract.extension"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists():
            return "Bản ghi không tồn tại"
        return request.render(
            "sv_hr_custom.upload_contract_template", {"record": rec, "token": token}
        )

    @http.route(
        "/contract/upload/submit",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=False,
    )
    def upload_submit(self, **post):
        token = post.get("token")
        file = post.get("file")
        rec = (
            request.env["contract.extension"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists() or not file:
            return "Tải lên thất bại. Vui lòng thử lại."
        if rec.state not in ["draft", "waiting"]:
            return "Trạng thái hiện tại không cho phép tải lên file."

        file_content = file.read()
        file_base64 = base64.b64encode(file_content)
        is_employee_upload = rec.employee_token == token

        attachment = (
            request.env["ir.attachment"]
            .sudo()
            .create(
                {
                    "name": file.filename,
                    "datas": file_base64.decode(),  # chuyển bytes -> str
                    "res_model": "contract.extension",
                    "res_id": rec.id,
                    "mimetype": file.content_type,
                }
            )
        )

        if is_employee_upload:
            rec.sudo().write({"employee_file": [(6, 0, [attachment.id])]})
        else:
            rec.sudo().write({"manager_file": [(6, 0, [attachment.id])]})

        return request.render("sv_hr_custom.upload_thank_you_template")

    @http.route(
        "/management/upload/<string:token>", type="http", auth="public", website=True
    )
    def management_upload_form(self, token):
        rec = (
            request.env["probationary.management"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists():
            return "Bản ghi không tồn tại"
        return request.render(
            "sv_hr_custom.upload_management_template", {"record": rec, "token": token}
        )

    @http.route(
        "/management/upload/submit",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=False,
    )
    def management_upload_submit(self, **post):
        token = post.get("token")
        file = post.get("file")
        rec = (
            request.env["probationary.management"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists() or not file:
            return "Tải lên thất bại. Vui lòng thử lại."
        if rec.state not in ["draft", "waiting"]:
            return "Trạng thái hiện tại không cho phép tải lên file."
        file_content = file.read()
        file_base64 = base64.b64encode(file_content)
        is_employee_upload = rec.employee_token == token

        attachment = (
            request.env["ir.attachment"]
            .sudo()
            .create(
                {
                    "name": file.filename,
                    "datas": file_base64.decode(),
                    "res_model": "probationary.management",
                    "res_id": rec.id,
                    "mimetype": file.content_type,
                }
            )
        )

        if is_employee_upload:
            rec.sudo().write({"employee_file": [(6, 0, [attachment.id])]})
        else:
            rec.sudo().write({"manager_file": [(6, 0, [attachment.id])]})

        return request.render("sv_hr_custom.upload_thank_you_template")

    @http.route(
        "/challenge_employee/upload/<string:token>",
        type="http",
        auth="public",
        website=True,
    )
    def challenge_employee_upload_form(self, token):
        rec = (
            request.env["challenge.employee"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists():
            return "Bản ghi không tồn tại"
        return request.render(
            "sv_hr_custom.upload_challenge_employee_template",
            {"record": rec, "token": token},
        )

    @http.route(
        "/challenge_employee/upload/submit",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=False,
    )
    def challenge_employee_upload_submit(self, **post):
        token = post.get("token")
        file = post.get("file")
        rec = (
            request.env["challenge.employee"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists() or not file:
            return "Tải lên thất bại. Vui lòng thử lại."
        if rec.state not in ["draft", "waiting"]:
            return "Trạng thái hiện tại không cho phép tải lên file."
        file_content = file.read()
        file_base64 = base64.b64encode(file_content)
        is_employee_upload = rec.employee_token == token

        attachment = (
            request.env["ir.attachment"]
            .sudo()
            .create(
                {
                    "name": file.filename,
                    "datas": file_base64.decode(),
                    "res_model": "challenge.employee",
                    "res_id": rec.id,
                    "mimetype": file.content_type,
                }
            )
        )

        if is_employee_upload:
            rec.sudo().write({"employee_file": [(6, 0, [attachment.id])]})
        else:
            rec.sudo().write({"manager_file": [(6, 0, [attachment.id])]})

        return request.render("sv_hr_custom.upload_thank_you_template")

    @http.route(
        "/challenge_management/upload/<string:token>",
        type="http",
        auth="public",
        website=True,
    )
    def challenge_management_upload_form(self, token):
        rec = (
            request.env["challenge.management"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists():
            return "Bản ghi không tồn tại"
        return request.render(
            "sv_hr_custom.upload_challenge_management_template",
            {"record": rec, "token": token},
        )

    @http.route(
        "/challenge_management/upload/submit",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=False,
    )
    def challenge_management_upload_submit(self, **post):
        token = post.get("token")
        file = post.get("file")
        rec = (
            request.env["challenge.management"]
            .sudo()
            .search(
                ["|", ("employee_token", "=", token), ("manager_token", "=", token)],
                limit=1,
            )
        )
        if not rec.exists() or not file:
            return "Tải lên thất bại. Vui lòng thử lại."
        if rec.state not in ["draft", "waiting"]:
            return "Trạng thái hiện tại không cho phép tải lên file."
        file_content = file.read()
        file_base64 = base64.b64encode(file_content)
        is_employee_upload = rec.employee_token == token

        attachment = (
            request.env["ir.attachment"]
            .sudo()
            .create(
                {
                    "name": file.filename,
                    "datas": file_base64.decode(),
                    "res_model": "challenge.management",
                    "res_id": rec.id,
                    "mimetype": file.content_type,
                }
            )
        )

        if is_employee_upload:
            rec.sudo().write({"employee_file": [(6, 0, [attachment.id])]})
        else:
            rec.sudo().write({"manager_file": [(6, 0, [attachment.id])]})

        return request.render("sv_hr_custom.upload_thank_you_template")
