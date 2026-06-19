import logging
import json
from odoo import api, http, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.http import request
import base64
import odoo
from odoo import api, http, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.http import request

from odoo.exceptions import ValidationError, UserError, MissingError, AccessError, AccessDenied
from .exceptions import APIException, UnauthorizedException, DisallowedHost, DecryptionError

_logger = logging.getLogger(__name__)


def api_exception_handler(exc):
    """
    Hàm xử lý lỗi tập trung được map tương đương với @app.exception_handler của FastAPI.
    Nhận vào đối tượng Exception và trả về JSON Response với mã lỗi HTTP chính xác.
    """
    try:
        if request and request.env and request.env.cr:
            request.env.cr.rollback()
    except Exception:
        pass

    if (
            isinstance(exc, (UnauthorizedException, AccessError, AccessDenied))
            or "Access Denied" in getattr(exc, 'message', str(exc))
            or "AccessDenied" in exc.__class__.__name__
    ):
        return request.make_json_response({
            "message": getattr(exc, 'message', "Thông tin xác thực không chính xác hoặc không có quyền."),
            "data": None,
            "code": 0
        }, status=401)

    if isinstance(exc, DisallowedHost):
        return request.make_json_response({
            "message": getattr(exc, 'message', str(exc)),
            "data": None,
            "code": 0
        }, status=403)

    if isinstance(exc, (APIException, DecryptionError)):
        return request.make_json_response({
            "message": getattr(exc, 'message', exc.args[0] if exc.args else str(exc)),
            "data": None,
            "code": 0
        }, status=400)

    if isinstance(exc, (ValidationError, UserError)):
        return request.make_json_response({
            "message": str(exc),
            "data": None,
            "code": 0
        }, status=422)

    if isinstance(exc, MissingError):
        return request.make_json_response({
            "message": "Dữ liệu không tồn tại hoặc đã bị xóa trên hệ thống.",
            "data": None,
            "code": 0
        }, status=404)

    if isinstance(exc, json.JSONDecodeError):
        return request.make_json_response({
            "message": f"Dữ liệu JSON gửi lên sai cú pháp: {str(exc)}",
            "data": None,
            "code": 0
        }, status=400)
    _logger.error("Internal Server Error on API: %s", str(exc), exc_info=True)
    return request.make_json_response({
        "message": f"Internal Server Error: {str(exc)}",
        "data": None,
        "code": 0
    }, status=500)

class MainController(http.Controller):

    def _sanitize_and_get_model(self, model_name):
        sanitized_model = model_name.replace("-", ".")
        if sanitized_model not in request.env:
            return None
        return request.env[sanitized_model]


    @http.route(
        "/api/models/<string:model_name>/execute/<string:func_name>",
        type="http",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def api_generic_execute_func(self, model_name, func_name):
        try:
            model_env = self._sanitize_and_get_model(model_name)
            if model_env is None:
                return request.make_json_response(
                {
                    "message": f"Model '{model_name}' not found.",
                    "data": None,
                    "code": 0
                },
                status = 400
                )

            body_data = json.loads(request.httprequest.data or "{}")
            args = body_data.get("args", [])
            func_kwargs = body_data.get("kwargs", body_data)
            context = body_data.get("context", {})

            if context:
                model_env = model_env.with_context(**context)

            if not hasattr(model_env, func_name):
                return request.make_json_response(
                    {
                        "message": f"Function '{func_name}' not found on model '{model_name}'.",
                        "data": None,
                        "code": 0
                    },
                    status=400
                )

            res = getattr(model_env, func_name)(*args, **func_kwargs)
            return request.make_json_response({"data": res})

        except Exception as exc:
            _logger.error(
                "Error executing %s on %s: %s", func_name, model_name, str(exc)
            )
            return api_exception_handler(exc)

    @http.route(
        "/api/models/<string:model_name>/upload_files/<string:func_name>",
        type="http",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def api_generic_upload_files(self, model_name, func_name):
        try:
            model_env = self._sanitize_and_get_model(model_name)
            if model_env is None:
                return request.make_response(
                    '{"message": "Model not found."}',
                    headers=[("Content-Type", "application/json")],
                )

            params = request.params
            res_id = int(params.get("res_id", 0))
            context_str = params.get("context", "{}")

            try:
                context = json.loads(context_str)
            except Exception:
                context = {}
            file_data_list = []
            files = request.httprequest.files.getlist("files")

            for upload_file in files:
                file_content = upload_file.read()
                base64_content = base64.b64encode(file_content).decode("utf-8")
                file_data_list.append(
                    {
                        "name": upload_file.filename,
                        "datas": base64_content,
                        "mimetype": upload_file.content_type,
                        "res_id": res_id,
                        "res_model": model_env._name,
                    }
                )

            if not hasattr(model_env, func_name):
                return request.make_response(
                    '{"message": "Function not found."}',
                    headers=[("Content-Type", "application/json")],
                )

            if context:
                model_env = model_env.with_context(**context)

            res = getattr(model_env, func_name)(res_id, file_data_list)
            return request.make_response(
                json.dumps({"data": res, "message": "Upload success"}),
                headers=[("Content-Type", "application/json")],
            )

        except Exception as exc:
            _logger.error("Error in upload files to %s: %s", model_name, str(exc))
            return api_exception_handler(exc)

    @http.route(
        "/api/models/<string:model_name>/download_file/<int:attachment_id>",
        type="http",
        auth="user",
        methods=["GET"],
        csrf=False,
    )
    def api_generic_download_file(self, attachment_id):
        try:
            attachment = request.env["ir.attachment"].sudo().browse(attachment_id)
            if not attachment.exists() or not attachment.datas:
                return request.make_response("File Not Found", status=404)

            file_content = base64.b64decode(attachment.datas)
            mimetype = attachment.mimetype or "application/octet-stream"
            file_name = attachment.name or "file"

            return request.make_response(
                file_content,
                headers=[
                    ("Content-Type", mimetype),
                    ("Content-Length", str(len(file_content))),
                    ("Content-Disposition", f'attachment; filename="{file_name}"'),
                ],
            )
        except Exception as exc:
            _logger.error(
                "Error downloading attachment %s: %s", attachment_id, str(exc)
            )
            return api_exception_handler(exc)

    @http.route(
        "/api/models/search/<string:model_name>",
        type="http",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def generic_model_search(self, model_name):
        try:
            sanitized_model = model_name.replace("-", ".")
            if sanitized_model not in request.env:
                return request.make_json_response(
                    {
                        "message": f"Model '{sanitized_model}' does not exist.",
                        "data": None,
                        "code": 0
                    },
                    status=400
                )
            body_data = json.loads(request.httprequest.data or "{}")
            domain = body_data.get("domain", [])
            fields_list = body_data.get("fields", [])
            offset = int(body_data.get("offset", 0))
            limit_val = body_data.get("limit", 0)
            limit = int(limit_val) if limit_val else None
            order = body_data.get("order", False) or None
            count = body_data.get("count", False)
            context = body_data.get("context", {})
            model_env = request.env[sanitized_model].with_context(**context)
            res = model_env.search_read(
                domain=domain,
                fields=fields_list,
                offset=offset,
                limit=limit,
                order=order,
            )
            if count:
                total = model_env.search_count(domain)
                return request.make_json_response({"data": res, "total": total})
            return request.make_json_response({"data": res})
        except Exception as exc:
            _logger.error(
                "Error during generic search on model %s: %s", model_name, str(exc)
            )
            return api_exception_handler(exc)

    @http.route("/recheck/image/<int:attachment_id>", type="http", auth="none")
    def get_recheck_image(self, attachment_id, **kwargs):
        """
        Serve the recheck image for a given attachment ID.
        :param attachment_id: The ID of the attachment record.
        :return: The image data or a 404 error if not found.
        """
        db = kwargs.get("db")
        if not db:
            all_dbs = http.db_list(force=True)
            if len(all_dbs) == 1:
                db = all_dbs[0]
        try:
            db_registry = Registry(db)
            with db_registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                attachment = env["ir.attachment"].sudo().browse(attachment_id)
                # if not attachment.public:
                #     raise AccessDenied
                return attachment._to_http_stream_with_db(db).get_response(
                    as_attachment=kwargs.get("download")
                )
        except Exception as exc:
            _logger.error("Error serving recheck image: %s", e)
            return api_exception_handler(exc)

    @http.route(
        "/app/signup/user", type="http", auth="none", methods=["POST"], csrf=False
    )
    def app_signup_user(self):
        try:
            payload = json.loads(request.httprequest.data or "{}")
            name = payload.get("name")
            email = payload.get("email")
            login = payload.get("login") or email
            password = payload.get("pass_wd")
            phone = payload.get("phone")
            if not name or not email or not password:
                return request.make_json_response(
                    {"result": False, "message": "Missing required fields.", "data": None,
                        "code": 0}, status=400
                )
            db_name = request.session.db or request.httprequest.headers.get(
                "X-Odoo-Db-Filter"
            )
            if not db_name:
                dbs = odoo.service.db.list_dbs()
                db_name = dbs[0] if dbs else False
            if not db_name:
                return request.make_json_response(
                    {"result": False, "message": "Database could not be resolved.", "data": None,
                        "code": 0},
                    status=400,
                )

            registry = odoo.modules.registry.Registry(db_name)
            with registry.cursor() as cr:
                sudo_env = api.Environment(cr, odoo.SUPERUSER_ID, {})
                existed = sudo_env["res.users"].search([("login", "=", login)], limit=1)
                if existed:
                    return request.make_json_response(
                        {"result": False, "message": "Login or Email already exists.", "data": None,
                        "code": 0},
                        status=400,
                    )
                employee_fields = sudo_env["hr.employee"].fields_get()
                required_fields = [
                    fname
                    for fname, field in employee_fields.items()
                    if field.get("required") and not field.get("readonly")
                ]
                partner = sudo_env["res.partner"].create(
                    {"name": name, "email": email, "phone": phone}
                )
                company = sudo_env["res.company"].search([], limit=1)
                user = sudo_env["res.users"].create(
                    {
                        "name": name,
                        "login": login,
                        "email": email,
                        "password": password,
                        "partner_id": partner.id,
                        "company_id": company.id,
                        "company_ids": [(6, 0, [company.id])],
                    }
                )
                if user:
                    try:
                        user.with_company(company).action_create_employee()
                    except Exception as exc:
                        _logger.error(
                            "Failed to execute action_create_employee: %s", str(exc)
                        )
                        return api_exception_handler(exc)
                return request.make_json_response(
                    {
                        "result": True,
                        "user_id": user.id,
                        "message": "User and employee profile registered successfully.",
                    }
                )
        except Exception as global_exc:
            _logger.error(
                "Global system error during signup execution: %s", str(global_exc)
            )
            return api_exception_handler(exc)

    @http.route(
        "/app/forgot-password",
        type="jsonrpc",
        auth="none",
        methods=["POST"],
        csrf=False,
    )
    def app_forgot_password(self):
        data = json.loads(request.httprequest.data)
        login = data.get("login")
        user = request.env["res.users"].sudo().search([("login", "=", login)], limit=1)
        if not user:
            return {"result": False, "message": "Email không tồn tại"}
        user.partner_id.signup_prepare()
        reset_url = user.partner_id._get_signup_url_for_action(action=None)[
            user.partner_id.id
        ]
        mail_server = request.env["ir.mail_server"].sudo().search([], limit=1)
        email_from = mail_server.smtp_user
        email_to = user.email or user.partner_id.email
        try:
            template = request.env.ref("sv_hr.email_template_forgot_password_app")
            ctx = {
                "reset_url": reset_url,
                "email_from": email_from,
                "email_to": email_to,
            }
            template.sudo().with_context(**ctx).send_mail(
                user.id,
                force_send=True,
                email_values={
                    "email_from": email_from,
                    "email_to": email_to,
                },
            )

            return {"message": "Link đặt lại mật khẩu đã được gửi đến email của bạn"}
        except Exception as exc:
            return api_exception_handler(exc)

    @http.route(
        "/api/app/login-logo", type="http", auth="public", methods=["GET"], csrf=False
    )
    def get_mobile_login_logo(self):
        try:
            company = (
                request.env["res.company"].sudo().search([], order="id asc", limit=1)
            )
            if not company or not company.logo:
                return request.make_response(
                    b"", headers=[("Content-Type", "image/png")]
                )

            logo_base64 = company.logo
            image_data = base64.b64decode(logo_base64)
            if image_data.startswith(b"\x89PNG"):
                mime_type = "image/png"
            elif image_data.startswith(b"\xff\xd8\xff"):
                mime_type = "image/jpeg"
            elif image_data.startswith(b"GIF8"):
                mime_type = "image/gif"
            elif image_data.startswith(b"RIFF") and image_data[8:12] == b"WEBP":
                mime_type = "image/webp"
            else:
                mime_type = "application/octet-stream"
            return request.make_response(
                image_data,
                headers=[
                    ("Content-Type", mime_type),
                    ("Content-Length", str(len(image_data))),
                    ("Cache-Control", "max-age=86400, public"),
                ],
            )
        except Exception as exc:
            return api_exception_handler(exc)
