from odoo import fields, models, api
from odoo.exceptions import ValidationError, UserError

from odoo.tools.safe_eval import pytz


class HrPayslip(models.Model):
    _inherit = "hr.payslip"

    @api.model
    def get_list_payslip(self, **kwargs):
        """
                API mobile gọi để lấy danh sách phiếu lương của bản thân
                """
        user_id = self._uid
        offset = kwargs.get('offset', 0)
        limit = kwargs.get('limit', 50)
        date_from = kwargs.get('date_from')
        date_to = kwargs.get('date_to')
        employee = self.env['hr.employee'].search([('user_id', '=', user_id)], limit=1)
        if not employee:
            return {"total": 0, "offset": offset, "limit": limit, "records": []}
        domain = [('employee_id', '=', employee.id), ('state', 'in', ('validated', 'paid'))]
        if date_from:
            domain.append(('date_from', '>=', date_from))
        if date_to:
            domain.append(('date_to', '<=', date_to))
        payslips = self.sudo().search(domain, offset=offset, limit=limit, order="date_from desc")
        total_count = self.sudo().search_count(domain)
        result = []
        for slip in payslips:
            result.append({
                "id": slip.id,
                "name": slip.name or '',
                "employee_id": slip.employee_id.id,
                "employee_name": slip.employee_id.name,
                "employee_code": slip.employee_id.employee_code or '',
                "date_from": slip.date_from,
                "date_to": slip.date_to,
            })
        data = {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result
        }
        return data

    @api.model
    def get_salary_payslip_details(self, **kwargs):
        """
        API mobile gọi để lấy chi tiết một phiếu lương cụ thể
        """
        payslip_id = kwargs.get('id', 0)
        if not payslip_id:
            raise ValidationError('Thiếu ID phiếu lương.')
        payslip = self.sudo().browse(payslip_id)
        if not payslip.exists():
            raise UserError(f"Không tìm thấy phiếu lương với ID: {payslip_id}.")
        result = [{
            "id": payslip.id,
            "name": payslip.name if payslip.name else '',
            "date_from": payslip.date_from,
            "date_to": payslip.date_to,
            "employee_id": payslip.employee_id.id,
            "employee_name": payslip.employee_id.name,
            "employee_code": payslip.employee_id.employee_code,
            "job_name": payslip.employee_id.job_id.name if payslip.employee_id.job_id else '',

        }]
        data = {
            "records": result
        }
        return data
