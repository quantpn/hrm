# -*- coding: utf-8 -*-

from odoo import http, _
from odoo.http import request
import logging


_logger = logging.getLogger(__name__)

class EmployeeController(http.Controller):

    @http.route('/api/models/hr-employee/execute/get_all_pending_approvals_mobile', type='json', auth='user', methods=['POST'], csrf=False)
    def get_all_pending_approvals_mobile(self):
        """
        API Endpoint for Mobile App to fetch the summary counts and detailed lists
        of all pending approval requests waiting for the currently logged-in user.
        """
        try:
            employee_model = request.env['hr.employee']
            pending_approvals_data = employee_model.get_all_pending_approvals_mobile()

            return {
                'status': 'success',
                'data': pending_approvals_data
            }

        except Exception as exc:
            _logger.error("Error occurred while fetching pending approvals for mobile: %s", str(exc))
            return {
                'status': 'error',
                'message': _("An error occurred while retrieving pending approval requests.")
            }

    @http.route('/api/models/hr-employee/execute/get_pending_approvals_count_only', type='json', auth='user', methods=['POST'], csrf=False)
    def get_pending_approvals_count_only(self):
        """
        Lightweight API Endpoint for Mobile App to get only the total count
        of pending approvals. Ideal for notification badges.
        """
        try:
            # Access the model via request environment
            employee_model = request.env['hr.employee']

            # Call the lightweight model function to get total count
            count_data = employee_model.get_pending_approvals_count_only()

            return {
                'status': 'success',
                'data': count_data
            }

        except Exception as exc:
            _logger.error("Error occurred while fetching pending approvals count: %s", str(exc))
            return {
                'status': 'error',
                # Translatable error message for the mobile app UI
                'message': _("An error occurred while retrieving the approval count.")
            }

    @http.route('/api/models/hr-employee/execute/get_employee_social_insurance', type='json', auth='user', methods=['POST'], csrf=False)
    def get_employee_social_insurance_data(self):
        try:
            employee_model = request.env['hr.employee']
            result = employee_model.get_employee_social_insurance()

            return {
                'status': 'success',
                'data': result
            }

        except Exception as exc:
            _logger.error("Error occurred while fetching employee social insurance: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/execute/get_employee_health_insurance', type='json', auth='user', methods=['POST'], csrf=False)
    def get_employee_health_insurance_data(self):
        try:
            employee_model = request.env['hr.employee']
            result = employee_model.get_employee_health_insurance()
            return {
                'status': 'success',
                'data': result
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching employee health insurance: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }

    @http.route('/api/models/hr-employee/execute/get_employee_taxes', type='json', auth='user', methods=['POST'], csrf=False)
    def get_employee_taxes_data(self):
        try:
            employee_model = request.env['hr.employee']
            result = employee_model.get_employee_taxes()
            return {
                'status': 'success',
                'data': result
            }
        except Exception as exc:
            _logger.error("Error occurred while fetching employee taxes: %s", str(exc))
            return {
                'status': 'error',
                'message': str(exc)
            }
