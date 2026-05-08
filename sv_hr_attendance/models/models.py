# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import models, api, fields
import pytz


class BaseModel(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def to_vn_datetime(self, dt):
        """
        Chuyển đổi đối tượng datetime từ UTC sang múi giờ Việt Nam (GMT+7)
        và trả về dưới dạng chuỗi định dạng YYYY-MM-DD HH:MM:SS.
        """
        if not dt:
            return ''
        if isinstance(dt, str):
            try:
                dt = fields.Datetime.to_datetime(dt)
            except Exception:
                return dt
        VN_TZ = pytz.timezone('Asia/Ho_Chi_Minh')
        if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
            dt_utc = pytz.utc.localize(dt)
        else:
            dt_utc = dt
        dt_vn = dt_utc.astimezone(VN_TZ)
        return dt_vn.strftime('%Y-%m-%d %H:%M:%S')
