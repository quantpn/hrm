# -*- coding: utf-8 -*-
from odoo import http, api
from odoo.http import request
import odoo
import json

class MobileAuth(http.Controller):

    @http.route('/api/login', type='http', auth='none', methods=['POST'], csrf=False)
    def mobile_login(self):
        data = json.loads(request.httprequest.data or '{}')
        db = data.get('db')
        login = data.get('username')
        password = data.get('password')
        if not db or not login or not password:
            return request.make_json_response({
                "status": "error",
                "message": "Login information is missing."
            }, status=400)
        if not http.db_filter([db]):
            return request.make_json_response({
                "status": "error",
                "message": "Database does not exist."
            }, status=400)
        try:
            registry = odoo.modules.registry.Registry(db)
            with registry.cursor() as cr:
                env = api.Environment(cr, odoo.SUPERUSER_ID, {})
                credential = {
                    'login': login,
                    'password': password,
                    'type': 'password'
                }
                auth_info = request.session.authenticate(env, credential)
                if auth_info and auth_info.get('uid'):
                    request.session.db = db
                    request._save_session(env)
                    return request.make_json_response({
                        "access_token": request.session.sid,
                        "token_type": "bearer",
                        "uid": auth_info['uid'],
                        "name": env['res.users'].browse(auth_info['uid']).name
                    })
                return {'error': 'Incorrect login information'}
        except Exception as e:
            return request.make_json_response({
                "status": "error",
                "message": f"Internal server error: {str(e)}"
            }, status=500)
