# -*- coding: utf-8 -*-
import logging
import json
from odoo import api, http, SUPERUSER_ID
from odoo.modules.registry import Registry
from odoo.http import request
_logger = logging.getLogger(__name__)


class RecheckController(http.Controller):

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
