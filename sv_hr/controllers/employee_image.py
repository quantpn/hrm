# -*- coding: utf-8 -*-
import base64
from odoo import http
from odoo.http import request


class EmployeeAvatarController(http.Controller):

    @http.route('/employee/avatar/<int:employee_id>', type='http', auth='public')
    def employee_avatar(self, employee_id):
        employee = request.env['hr.employee'].sudo().browse(employee_id)
        if not employee.exists() or not employee.image_1920:
            return request.make_response(
                b'', headers=[('Content-Type', 'image/png')]
            )

        image_data = base64.b64decode(employee.image_1920)

        # Nhận diện định dạng ảnh dựa trên các byte đầu tiên (Magic Numbers)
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
