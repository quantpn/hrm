import logging
import os
from odoo import http
from odoo.http import request
from odoo.tools.misc import file_path
import json

_logger = logging.getLogger(__name__)


def _initialize_firebase():
    try:
        import firebase_admin
        from firebase_admin import credentials

        if not firebase_admin._apps:
            try:
                cert_path = file_path("sv_hr/conf/service-account.json")
            except FileNotFoundError:
                try:
                    cert_path = file_path("sv_hr/data/service-account.json")
                except FileNotFoundError:
                    cert_path = False
            if cert_path and os.path.exists(cert_path):
                cred = credentials.Certificate(cert_path)
                firebase_admin.initialize_app(cred)
                _logger.info("Firebase Admin SDK successfully initialized for Odoo 19.")
            else:
                _logger.warning(
                    "Firebase service-account.json credential file not found."
                )
    except ImportError:
        _logger.error(
            "Required dependency missing: Please execute 'pip install firebase-admin --break-system-packages'"
        )
    except Exception as firebase_exc:
        _logger.error("Firebase Admin SDK initialization failed: %s", str(firebase_exc))


_initialize_firebase()


class SavaniFcmTokenController(http.Controller):
    @http.route(
        "/api/update-device-token",
        type="http",
        auth="user",
        methods=["POST"],
        csrf=False,
    )
    def update_device_token(self):
        try:
            body_data = json.loads(request.httprequest.data or "{}")
            fcm_token = body_data.get("fcm_token")
            employee_id = body_data.get("employee_id")
            if not fcm_token or not employee_id:
                return request.make_json_response(
                    {
                        "code": 0,
                        "message": "Missing mandatory fields: fcm_token or employee_id.",
                    }
                )
            employee = request.env["hr.employee"].browse(int(employee_id))
            if not employee.exists():
                return request.make_json_response(
                    {
                        "code": 0,
                        "message": f"Employee record with ID {employee_id} does not exist.",
                    }
                )
            employee.write({"fcm_token": fcm_token})
            return request.make_json_response(
                {"code": 1, "message": "Device token updated successfully."}
            )
        except Exception as exc:
            _logger.error(
                "Failed to update FCM token for employee ID %s: %s",
                employee_id,
                str(exc),
            )
            return request.make_json_response(
                {"code": 0, "message": f"Internal server error occurred: {str(exc)}"}
            )
