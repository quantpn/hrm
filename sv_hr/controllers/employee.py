# -*- coding: utf-8 -*-
import base64
from odoo import http, _
from odoo.http import request
import logging
import json

_logger = logging.getLogger(__name__)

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

    @http.route('/api/models/hr-employee/execute/get_org_chart', type='json', auth='user', methods=['POST'], csrf=False)
    def get_employee_org_chart(self, employee_id=None):
        try:
            employee_model = request.env['hr.employee']
            org_chart_data = employee_model.get_org_chart(employee_id=employee_id)
            return {
                'status': 'success',
                'data': org_chart_data
            }

        except Exception as exc:
            return {
                'status': 'error',
                'message': _("An error occurred while fetching the organizational chart data.")
            }

    @http.route('/api/models/hr-employee/execute/get_approval_infor', type='json', auth='user', methods=['POST'], csrf=False)
    def get_user_approval_permissions(self):
        try:
            employee_model = request.env['hr.employee']
            permissions_data = employee_model.get_approval_infor()

            return {
                'status': 'success',
                'data': permissions_data
            }

        except Exception as exc:
            _logger.error("Error occurred while fetching approval permissions: %s", str(exc))
            return {
                'status': 'error',

                'message': _("An error occurred while evaluating your approval permissions.")
            }

    @http.route('/api/models/hr-employee/upload_files/change_avatar', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_avatar(self):
        """
        API Endpoint to handle multipart/form-data for updating employee avatar.
        Expects 'employee_id' in form fields and 'files' in uploaded files.
        """
        try:

            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')

            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: employee_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )

            employee_id = int(employee_id_raw)


            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )

            target_file = uploaded_files[0]
            file_content = target_file.read()
            base64_encoded = base64.b64encode(file_content).decode('utf-8')

            file_data_list = [{
                'name': target_file.filename,
                'datas': base64_encoded,
                'mimetype': target_file.content_type,
                'res_id': employee_id,
                'res_model': 'hr.employee',
            }]

            employee_model = request.env['hr.employee']
            success = employee_model.change_avatar(employee_id, file_data_list)
            if success:
                return request.make_response(
                    json.dumps({'status': 'success', 'message': _("Avatar updated successfully.")}),
                    headers=[('Content-Type', 'application/json')]
                )

            return request.make_response(
                json.dumps({'status': 'error', 'message': _("Failed to change avatar.")}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

        except Exception as exc:
            _logger.error("Error occurred while uploading employee avatar: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/get_employee_profile_attachments', type='json', auth='user', methods=['POST'], csrf=False)
    def get_employee_profile_attachments(self):
        """
        API Endpoint to fetch all profile attachments (such as CV, ID Card, etc.)
        associated with the currently logged-in employee.
        """
        try:
            employee_model = request.env['hr.employee']
            attachments_data = employee_model.get_employee_profile_attachments()

            return {
                'status': 'success',
                'data': attachments_data
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching employee profile attachments: %s", str(exc))
            return {
                'status': 'error',
                'message': _("An error occurred while retrieving your profile attachments.")
            }

    @http.route('/api/models/hr-employee/execute/get_company_profile_attachments', type='json', auth='user', methods=['POST'], csrf=False)
    def get_company_profile_attachments(self):
        try:
            employee_model = request.env['hr.employee']
            company_attachments = employee_model.get_company_profile_attachments()
            return {
                'status': 'success',
                'data': company_attachments
            }

        except Exception as exc:
            _logger.error("Error occurred while fetching company profile attachments: %s", str(exc))
            return {
                'status': 'error',
                'message': _("An error occurred while retrieving your company documents.")
            }

    @http.route('/api/models/hr-employee/upload_files/upload_citizen_id', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_citizen_id(self):
        """
        API Endpoint to handle multipart/form-data for uploading Citizen ID (CCCD).
        Expects 'res_id' in form fields and multiple 'files' in uploaded files.
        """
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')

            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )

            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')

                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_citizen_id(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Citizen ID uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading citizen ID: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_citizen_id_card_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_citizen_id_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            attachment_id = body_data.get('attachment_id', False)
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_citizen_id_card_file(attachment_id=attachment_id)
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "File deleted successfully."))
                }

            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting citizen ID file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_curriculum_vitae', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_curriculum_vitae(self):
        """
        API Endpoint to handle multipart/form-data for uploading Curriculum Vitae (Sơ yếu lý lịch).
        Expects 'res_id' in form fields and multiple 'files' in uploaded files.
        """
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_curriculum_vitae(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Curriculum Vitae uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading curriculum vitae: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_curriculum_vitae_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_curriculum_vitae_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_curriculum_vitae_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Curriculum Vitae file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the Curriculum Vitae file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting curriculum vitae file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_birth_certificate', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_birth_certificate(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')

            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })
            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_birth_certificate(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Birth Certificate uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading birth certificate: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_birth_certificate_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_birth_certificate_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_birth_certificate_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Birth Certificate file deleted successfully."))
                }

            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the Birth Certificate file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting birth certificate file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_health_check', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_health_check(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')

            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })
            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_health_check(employee_id, file_data_list)

            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Health Check document uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading health check document: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_health_check_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_health_check_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_health_check_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Health Check file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the Health Check file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting health check file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_residence_certificate', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_residence_certificate(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_residence_certificate(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Residence Certificate uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading residence certificate: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_residence_certificate_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_residence_certificate_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_residence_certificate_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Residence Certificate file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the Residence Certificate file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting residence certificate file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_diploma', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_diploma(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_diploma(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Diploma uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading diploma: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_diploma_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_diploma_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_diploma_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Diploma file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the Diploma file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting diploma file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_staff_confirmation_letter', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_staff_confirmation_letter(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_staff_confirmation_letter(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Staff confirmation letter uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading staff confirmation letter: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_staff_confirmation_letter_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_staff_confirmation_letter_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_staff_confirmation_letter_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Staff confirmation letter file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the staff confirmation letter file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting staff confirmation letter file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_personnel_guarantee_letter', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_personnel_guarantee_letter(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_personnel_guarantee_letter(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Personnel guarantee letter uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading personnel guarantee letter: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_personnel_guarantee_letter_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_personnel_guarantee_letter_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_personnel_guarantee_letter_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Personnel guarantee letter file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the personnel guarantee letter file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting personnel guarantee letter file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_employee_other_document', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_other_document(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_employee_other_document(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("Other document uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading employee other document: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_employee_other_document_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_other_document_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_employee_other_document_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "Other document file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the other document file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting employee other document file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/upload_files/upload_cv_file', type='http', auth='user', methods=['POST'], csrf=False)
    def upload_employee_cv_file(self):
        try:
            form_data = request.httprequest.form
            employee_id_raw = form_data.get('res_id')
            if not employee_id_raw:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("Missing required field: res_id")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            employee_id = int(employee_id_raw)
            uploaded_files = request.httprequest.files.getlist('files')
            if not uploaded_files:
                return request.make_response(
                    json.dumps({'status': 'error', 'message': _("No files were uploaded.")}),
                    headers=[('Content-Type', 'application/json')],
                    status=400
                )
            file_data_list = []
            for target_file in uploaded_files:
                file_content = target_file.read()
                base64_encoded = base64.b64encode(file_content).decode('utf-8')
                file_data_list.append({
                    'name': target_file.filename,
                    'datas': base64_encoded,
                    'mimetype': target_file.content_type,
                    'res_id': employee_id,
                    'res_model': 'hr.employee',
                })

            employee_model = request.env['hr.employee']
            new_attachment_ids = employee_model.upload_cv_file(employee_id, file_data_list)
            return request.make_response(
                json.dumps({
                    'status': 'success',
                    'message': _("CV file uploaded successfully."),
                    'data': {
                        'attachment_ids': new_attachment_ids
                    }
                }),
                headers=[('Content-Type', 'application/json')]
            )
        except Exception as exc:
            _logger.error("Error occurred while uploading CV file: %s", str(exc))
            return request.make_response(
                json.dumps({'status': 'error', 'message': str(exc)}),
                headers=[('Content-Type', 'application/json')],
                status=500
            )

    @http.route('/api/models/hr-employee/execute/delete_cv_file_file', type='json', auth='user', methods=['POST'], csrf=False)
    def delete_employee_cv_file(self):
        try:
            body_data = request.dispatcher.jsonrequest or {}
            kwargs_data = body_data.get('kwargs', {})
            attachment_id = kwargs_data.get('attachment_id')
            if not attachment_id:
                return {
                    'status': 'error',
                    'message': _("Missing required parameter inside kwargs: attachment_id")
                }
            employee_model = request.env['hr.employee']
            result = employee_model.delete_cv_file_file(attachment_id=int(attachment_id))
            if result.get('success'):
                return {
                    'status': 'success',
                    'message': _(result.get('message', "CV file deleted successfully."))
                }
            return {
                'status': 'error',
                'message': _(result.get('message', "Failed to delete the CV file."))
            }
        except Exception as exc:
            _logger.error("Error occurred while deleting CV file: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }
