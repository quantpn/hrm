# -*- coding: utf-8 -*-
from odoo import http, api
from odoo.http import request
import odoo


class MobileAuth(http.Controller):

    @http.route('/api/login', type='json', auth='none', methods=['POST'], csrf=False)
    def mobile_login(self):
        data = request.get_json_data()
        db = data.get('db')
        login = data.get('username')
        password = data.get('password')
        if not db or not login or not password:
            return {'error': 'Login information is missing.'}
        if not http.db_filter([db]):
            return {'error': 'Database does not exist.'}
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
                    return {
                        "access_token": request.session.sid,
                        "token_type": "bearer",
                        "uid": auth_info['uid'],
                        "name": env['res.users'].browse(auth_info['uid']).name
                    }
                return {'error': 'Incorrect login information'}
        except Exception as e:
            return {'error': f"Error: {str(e)}"}
