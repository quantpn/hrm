from odoo import http
from odoo.http import request
import json
import base64
from odoo.exceptions import UserError

class AppController(http.Controller):

    @http.route('/api/models/hr-attendance-explanation/upload-evidence', type='http', auth='public', methods=['POST'],
                csrf=False)
    def upload_attendance_explanation_evidence(self, **kwargs):
        """
        API endpoint nhận file (multipart/form-data) và liên kết với phiếu giải trình.

        Dữ liệu mong đợi từ mobile app (trong Form Data):
        - explanation_id: int (ID của phiếu)
        - evidence_attachment_1, evidence_attachment_2, ...: file objects
        """
        try:
            # 1. Xác định ID phiếu giải trình
            explanation_id_str = kwargs.get('explanation_id')
            token = kwargs.get('token')
            if token != 'savani-hrm-app-token':
                return self._json_response({'success': False, 'message': 'Sai token.'}, 400)
            if not explanation_id_str:
                return self._json_response({'success': False, 'message': 'Thiếu explanation_id.'}, 400)

            explanation_id = int(explanation_id_str)
            explanation = request.env['hr.attendance.explanation'].sudo().browse(explanation_id)

            if not explanation.exists():
                return self._json_response({'success': False, 'message': f'Không tìm thấy phiếu giải trình ID: {explanation_id}.'}, 404)

            # 2. Xử lý các file
            files_to_attach = []

            # Các file được gửi qua Form Data sẽ nằm trong kwargs dưới dạng werkzeug.FileStorage
            for _, file_storage in kwargs.items():
                # Chúng ta chỉ quan tâm đến các key chứa file (có thể quy ước tên field, ví dụ: bắt đầu bằng 'evidence_attachment')
                if hasattr(file_storage, 'filename') and file_storage.filename:
                    # Đọc nội dung nhị phân của file
                    file_content_bytes = file_storage.read()

                    # Mã hóa nội dung file sang Base64 (định dạng Odoo lưu)
                    base64_encoded_data = base64.b64encode(file_content_bytes)

                    files_to_attach.append({
                        'filename': file_storage.filename,
                        'data_base64': base64_encoded_data,
                    })

            if not files_to_attach:
                return self._json_response({'success': False, 'message': 'Không tìm thấy tệp đính kèm nào được upload.'}, 400)

            # 3. Gọi hàm trong model để tạo file đính kèm
            explanation.add_evidence_attachments(files_to_attach)

            return self._json_response({
                'success': True,
                'message': f'Đã thêm thành công {len(files_to_attach)} bằng chứng vào phiếu {explanation.name}.'
            }, 200)

        except UserError as e:
            return self._json_response({'success': False, 'message': str(e)}, 403)
        except Exception as e:
            return self._json_response({'success': False, 'message': f"Lỗi hệ thống: {str(e)}"}, 500)

    def _json_response(self, data, status_code=200):
        """Hàm tiện ích để trả về response JSON."""
        return request.make_response(
            json.dumps(data),
            headers={'Content-Type': 'application/json'},
            status=status_code
        )
