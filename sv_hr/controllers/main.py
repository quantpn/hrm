# -*- coding: utf-8 -*-
import logging
import json
from odoo import api, http, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.http import request
import base64

_logger = logging.getLogger(__name__)


class MainController(http.Controller):

    @http.route('/recheck/image/<int:attachment_id>', type='http', auth='none')
    def get_recheck_image(self, attachment_id, **kwargs):
        """
        Serve the recheck image for a given attachment ID.
        :param attachment_id: The ID of the attachment record.
        :return: The image data or a 404 error if not found.
        """
        db = kwargs.get('db', None)
        if not db:
            all_dbs = http.db_list(force=True)
            if len(all_dbs) == 1:
                db = all_dbs[0]
        try:
            db_registry = Registry(db)
            with db_registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                attachment = env['ir.attachment'].sudo().browse(attachment_id)
                # if not attachment.public:
                #     raise AccessDenied
                return (
                    attachment
                    ._to_http_stream_with_db(db)
                    .get_response(as_attachment=kwargs.get("download"))
                )
        except Exception as e:
            _logger.error("Error serving recheck image: %s", e)
            return http.request.not_found()

    @http.route('/app/signup/user', type='http', auth='none', methods=['POST'], csrf=False)
    def app_signup_user(self):
        payload = json.loads(request.httprequest.data or '{}')
        name = payload.get('name')
        email = payload.get('email')
        login = payload.get('login') or email
        password = payload.get('pass_wd')
        phone = payload.get('phone')
        if not name or not email or not password:
            return request.make_json_response({
                "result": False,
                "message": "Thiếu dữ liệu bắt buộc"
            }, status=400)

        existed = request.env['res.users'].sudo().search([('login', '=', login)], limit=1)
        if existed:
            return request.make_json_response({
                "result": False,
                "message": "Email hoặc tài khoản đăng nhập đã tồn tại."
            }, status=400)

        partner = request.env['res.partner'].sudo().create({
            'name': name,
            'email': email,
            'phone': phone
        })
        company = request.env['res.company'].sudo().search([], limit=1)
        admin_env = request.env(user=SUPERUSER_ID)
        user = admin_env['res.users'].sudo().create({
            'name': name,
            'login': login,
            'email': email,
            'password': password,
            'partner_id': partner.id,
            'company_id': company.id,
            'company_ids': [(6, 0, [company.id])],
        })
        user.sudo().action_create_employee()

        return request.make_json_response({
            "result": True,
            "user_id": user.id,
            "message": "Đăng ký tài khoản thành công."
        })

    @http.route('/app/forgot-password', type='jsonrpc', auth='none', methods=['POST'], csrf=False)
    def app_forgot_password(self):
        data = json.loads(request.httprequest.data)
        login = data.get('login')
        user = request.env["res.users"].sudo().search([("login", "=", login)], limit=1)
        if not user:
            return {"result": False, "message": "Email không tồn tại"}
        user.partner_id.signup_prepare()
        reset_url = user.partner_id._get_signup_url_for_action(action=None)[user.partner_id.id]
        mail_server = request.env['ir.mail_server'].sudo().search([], limit=1)
        email_from = mail_server.smtp_user
        email_to = user.email or user.partner_id.email
        try:
            template = request.env.ref('sv_hr.email_template_forgot_password_app')
            ctx = {
                'reset_url': reset_url,
                'email_from': email_from,
                'email_to': email_to,
            }
            template.sudo().with_context(**ctx).send_mail(
                user.id,
                force_send=True,
                email_values={'email_from': email_from, 'email_to': email_to,}
            )

            return {
                "status": True,
                "message": "Link đặt lại mật khẩu đã được gửi đến email của bạn"
            }
        except Exception as e:
            return {"status": False, "message": f"Lỗi hệ thống khi gửi mail: {str(e)}"}


    @http.route('/api/models/hr-employee/execute/get_employee_infor', type='json', auth='user', methods=['POST'], csrf=False)
    def api_execute_get_employee_infor(self):
        try:
            current_user = request.env.user
            if not current_user:
                return {
                    'status': 'error',
                    'message': 'Invalid or expired session.'
                }
            employee_model = request.env['hr.employee']
            employee_data = employee_model.get_employee_infor()
            if not employee_data:
                return {
                    'status': 'error',
                    'message': 'This user account is not linked to any employee record.'
                }
            return {
                'status': 'success',
                'data': employee_data
            }
        except Exception as e:
            return {
                'status': 'error',
                'message': f'System error during API execution: {str(e)}'
            }

    @http.route('/api/app/login-logo', type='http', auth='public', methods=['GET'], csrf=False)
    def get_mobile_login_logo(self):
        try:
            company = request.env['res.company'].sudo().search([], order='id asc', limit=1)
            if not company or not company.logo:
                return request.make_response(b'', headers=[('Content-Type', 'image/png')])

            logo_base64 = company.logo
            image_data = base64.b64decode(logo_base64)
            if image_data.startswith(b'\x89PNG'):
                mime_type = 'image/png'
            elif image_data.startswith(b'\xff\xd8\xff'):
                mime_type = 'image/jpeg'
            elif image_data.startswith(b'GIF8'):
                mime_type = 'image/gif'
            elif image_data.startswith(b'RIFF') and image_data[8:12] == b'WEBP':
                mime_type = 'image/webp'
            else:
                mime_type = 'application/octet-stream'
            return request.make_response(
                image_data,
                headers=[
                    ('Content-Type', mime_type),
                    ('Content-Length', str(len(image_data))),
                    ('Cache-Control', 'max-age=86400, public')
                ]
            )
        except Exception:
            return request.make_response(b'', headers=[('Content-Type', 'image/png')])

    @http.route('/api/models/resource-calendar/execute/get_infor_calendar', type='json', auth='user', methods=['POST'], csrf=False)
    def get_employee_resource_calendar_info(self):
        try:
            resource_model = request.env['resource.calendar']
            result = resource_model.get_infor_calendar()
            return {
                'status': 'success',
                'data': result
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching calendar info: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/sv-division/execute/get_infor_employee_division', type='json', auth='user', methods=['POST'], csrf=False)
    def get_infor_employee_division(self):
        try:
            division_model = request.env['sv.division']
            result = division_model.get_infor_employee_division()
            return {
                'status': 'success',
                'data': result
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching division info: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/sv-employee-group/execute/get_infor_employee_group', type='json', auth='user', methods=['POST'], csrf=False)
    def get_infor_employee_group(self):
        try:
            group_model = request.env['sv.employee.group']
            result = group_model.get_infor_employee_group()
            return {
                'status': 'success',
                'data': result
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching group info: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-department/execute/get_infor_employee_department', type='json', auth='user', methods=['POST'], csrf=False)
    def get_infor_employee_department(self):
        try:
            department_model = request.env['hr.department']
            result = department_model.get_infor_employee_department()
            return {
                'status': 'success',
                'data': result
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching department info: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }
