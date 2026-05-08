# -*- coding: utf-8 -*-
from odoo import api, models, SUPERUSER_ID, _
from odoo.exceptions import AccessDenied, UserError, AccessError
import logging
from datetime import datetime

_logger = logging.getLogger(__name__)


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def app_change_password(self, **kwargs):
        """
        API Mobile: Đổi mật khẩu cho người dùng đang đăng nhập.

        :param kwargs: Chứa 'old_passwd' (mật khẩu cũ) và 'new_passwd' (mật khẩu mới).
        :return: Dict {'result': True, 'message': '...'}
        :raise: AccessDenied nếu mật khẩu cũ sai, UserError nếu mật khẩu mới trống.
        """
        user = self.env.user
        old_passwd = kwargs.get('old_passwd')
        new_passwd = kwargs.get('new_passwd')

        if not old_passwd:
            _logger.warning("API Change Password bị gọi nhưng không có mật khẩu cũ.")
            raise AccessDenied("Vui lòng cung cấp mật khẩu cũ.")
        if not new_passwd or len(new_passwd) < 1:
            raise UserError("Mật khẩu mới không được để trống.")

        credential = {
            'login': user.login,
            'password': old_passwd,
            'type': 'password'
        }

        try:
            user._check_credentials(credential, {'interactive': True})

        except AccessDenied as exc:
            _logger.warning("Người dùng %s nhập sai mật khẩu cũ qua API.", user.login)
            raise AccessDenied("Mật khẩu cũ không đúng.") from exc

        except Exception as e:
            _logger.error("Lỗi xác thực mật khẩu cũ cho user %s: %s", user.login, e)
            raise UserError("Lỗi hệ thống khi kiểm tra mật khẩu.") from e

        user._change_password(new_passwd)
        self.env.invalidate_all()
        _logger.info("Người dùng %s đã đổi mật khẩu thành công qua API mobile.", user.login)
        return {
            "result": True,
            "message": "Đổi mật khẩu thành công."
        }

    @api.model
    def app_delete_account(self, **kwargs):
        """
        API Mobile: Xóa tài khoản người dùng đang đăng nhập.
        """
        user = self.env.user
        password = kwargs.get("pass_wd")

        if not password:
            raise UserError("Vui lòng nhập mật khẩu để xác nhận xóa tài khoản.")

        if user.id == 1:
            raise UserError("Không thể xóa tài khoản quản trị.")

        # Xác thực mật khẩu
        try:
            user._check_credentials(
                {
                    "login": user.login,
                    "password": password,
                    "type": "password"
                },
                {"interactive": True}
            )
        except AccessDenied as exc:
            raise AccessDenied("Mật khẩu không đúng. Không thể xóa tài khoản.") from exc
        except Exception as exc:
            raise UserError("Lỗi hệ thống. Vui lòng thử lại sau.") from exc

        # Xóa tài khoản bằng superuser
        admin_env = self.env(user=SUPERUSER_ID)
        user_admin = admin_env['res.users'].browse(user.id)
        partner_admin = user_admin.partner_id

        try:
            employee = admin_env['hr.employee'].sudo().search([('user_id', '=', user.id)])
            if employee:
                employee.unlink()
            if user_admin.exists():
                user_admin.unlink()
            if partner_admin.exists():
                partner_admin.unlink()
        except Exception as exc:
            raise UserError("Không thể xóa tài khoản. Vui lòng thử lại sau.") from exc

        return {
            "result": True,
            "message": "Tài khoản của bạn đã được xóa thành công."
        }


    def action_create_employee(self):
        self.ensure_one()
        if self.env.company not in self.company_ids:
            raise AccessError(_("You are not allowed to create an employee because the user does not have access rights for %s", self.env.company.name))
        department = self.env['hr.department'].search([('code', '=', 'KHOTONG')], limit=1)
        area_category = self.env['area.category'].search([('type', '=', 'inventory')], limit=1)
        employee_code = f"{self.login}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        self.env['hr.employee'].create(dict(
            name=self.name,
            company_id=self.env.company.id,
            department_id=department.id if department else False,
            marital='single',
            area_category_id=area_category.id if area_category else False,
            employee_code=employee_code,
            **self.env['hr.employee']._sync_user(self)
        ))
