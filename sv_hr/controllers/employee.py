import base64
from odoo import http
from odoo.http import request
import logging
from .main import api_exception_handler

_logger = logging.getLogger(__name__)


class EmployeeAvatarController(http.Controller):
    @http.route("/employee/avatar/<int:employee_id>", type="http", auth="public")
    def employee_avatar(self, employee_id):
        try:
            employee = request.env["hr.employee"].sudo().browse(employee_id)
            if not employee.exists() or not employee.image_1920:
                return request.make_response(b"", headers=[("Content-Type", "image/png")])

            image_data = base64.b64decode(employee.image_1920)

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
