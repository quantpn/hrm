import json
import logging
from odoo import api, fields, http
from odoo.http import request
import odoo
from .main import api_exception_handler

_logger = logging.getLogger(__name__)


class MobileAuth(http.Controller):

    @http.route(
        "/api/login", type="http", auth="none", methods=["POST"], csrf=False
    )
    def mobile_login(self):
        try:
            data = json.loads(request.httprequest.data or "{}")
            db = data.get("db")
            login = data.get("username")
            password = data.get("password")

            if not db or not login or not password:
                return request.make_json_response(
                    {"message": "Login information is missing."}, status=400
                )
            if not http.db_filter([db]):
                return request.make_json_response(
                    {"message": "Database does not exist."}, status=400
                )

            try:
                request.update_env(user=odoo.SUPERUSER_ID, context={"init_db": db})
                env = request.env

                credential = {
                    "login": login,
                    "password": password,
                    "type": "password",
                }

                auth_info = request.session.authenticate(env, credential)
                if auth_info and auth_info.get("uid"):
                    uid = auth_info["uid"]
                    user_key_model = env["res.users.apikeys"].with_user(uid)
                    key_name = f"Mobile Login - {fields.Datetime.now()}"
                    expiration_date = fields.Datetime.add(fields.Datetime.now(), days=30)
                    api_key_string = user_key_model._generate(
                        scope=None,
                        name=key_name,
                        expiration_date=expiration_date
                    )
                    old_keys = env["res.users.apikeys"].sudo().search(
                        [
                            ("user_id", "=", uid),
                            ("name", "like", "Mobile Login -"),
                        ],
                        order="create_date asc",
                    )
                    if len(old_keys) > 5:
                        keys_to_delete = old_keys[: len(old_keys) - 5]
                        keys_to_delete.unlink()
                    env.cr.commit()
                    return request.make_json_response(
                        {
                            "access_token": api_key_string,
                            "token_type": "bearer",
                            "uid": uid,
                            "name": env["res.users"].browse(uid).name,
                        }
                    )

                return request.make_json_response(
                    {"error": "Incorrect login information"}, status=401
                )

            except Exception as e:
                _logger.error("Internal login error: %s", str(e))
                return request.make_json_response(
                    {"message": f"Internal server error: {str(e)}"}, status=500
                )

        except Exception as exc:
            if "api_exception_handler" in globals() or "api_exception_handler" in locals():
                return api_exception_handler(exc)
            return request.make_json_response(
                {"message": f"Bad request: {str(exc)}"}, status=400
            )
