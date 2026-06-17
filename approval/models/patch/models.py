import logging
from lxml import etree

from odoo import api, models, _


# Lưu ý: Đảm bảo các biến này tồn tại trong file ..approval hoặc định nghĩa lại tại đây
try:
    from ..approval import _BUTTON_FIELD_NAME, _current_approval_user_field
except ImportError:
    # Giá trị dự phòng nếu không import được
    _BUTTON_FIELD_NAME = "x_review_status"
    _current_approval_user_field = "x_current_approver_ids"

_logger = logging.getLogger(__name__)


class Base(models.AbstractModel):
    _inherit = "base"

    @api.model
    def get_view(self, view_id=None, view_type="form", **options):
        """
        Odoo 19: Ghi đè phương thức get_view (thay thế cho _get_view cũ).
        Phương thức này xử lý cấu trúc XML của View trước khi hiển thị lên trình duyệt.
        """
        # Gọi hàm super để lấy cấu trúc view mặc định
        res = super().get_view(view_id=view_id, view_type=view_type, **options)

        # Chỉ can thiệp nếu là Form view hoặc Search view
        if view_type not in ("form", "search"):
            return res

        # Kiểm tra xem model hiện tại có cấu hình phê duyệt hay không
        # Lưu ý: Model 'hr.contract' trong Odoo 18 giờ phải là 'hr.version' trong Odoo 19
        sql = """
            SELECT 1
            FROM approval_template at
            INNER JOIN ir_model im ON at.model_id = im.id
            WHERE im.model = %s
        """
        self._cr.execute(sql, [self._name])
        has_approval = self._cr.fetchone()

        if not has_approval:
            return res

        # Odoo 19 trả về arch dưới dạng String, cần chuyển về etree để xử lý
        arch = etree.fromstring(res["arch"])

        if view_type == "form":
            # Tìm thẻ <header>, nếu không có thì tạo mới
            header = arch.xpath("//header")
            if not header:
                form_node = arch.xpath("//form")
                if form_node:
                    new_header = etree.Element("header")
                    form_node[0].insert(0, new_header)
                    header = [new_header]

            if header:
                header_node = header[0]

                # 1. Thêm field ẩn để lưu trạng thái nút
                header_node.insert(
                    0,
                    etree.Element(
                        "field",
                        {
                            "name": _BUTTON_FIELD_NAME,
                            "invisible": "1",
                        },
                    ),
                )

                # 2. Nút Trình duyệt
                header_node.append(
                    etree.Element(
                        "button",
                        {
                            "name": "approval_submit",
                            "type": "object",
                            "string": _("Trình duyệt"),
                            "class": "oe_highlight",
                            "invisible": f"{_BUTTON_FIELD_NAME} != '4'",
                            "confirm": _("Xác nhận trình duyệt?"),
                        },
                    )
                )

                # 3. Nút Duyệt
                header_node.append(
                    etree.Element(
                        "button",
                        {
                            "name": "approval_accept",
                            "type": "object",
                            "string": _("Duyệt"),
                            "class": "oe_highlight",
                            "invisible": f"{_BUTTON_FIELD_NAME} not in ['1', '2']",
                            "confirm": _("Xác nhận duyệt?"),
                        },
                    )
                )

                # 4. Nút Từ chối
                header_node.append(
                    etree.Element(
                        "button",
                        {
                            "name": "action_open_reject_wizard",
                            "type": "object",
                            "string": _("Từ chối"),
                            "invisible": f"{_BUTTON_FIELD_NAME} not in ['1', '3']",
                        },
                    )
                )

                # 5. Xử lý riêng cho đơn nghỉ phép (hr.leave)
                if self._name == "hr.leave":
                    header_node.append(
                        etree.Element(
                            "button",
                            {
                                "name": "approval_set_to_draft",
                                "type": "object",
                                "string": _("Đưa về nháp"),
                                "invisible": f"{_BUTTON_FIELD_NAME} not in ['0', '5']",
                                "confirm": _("Xác nhận đưa về nháp?"),
                            },
                        )
                    )

                # 6. Nút Hủy phê duyệt
                header_node.append(
                    etree.Element(
                        "button",
                        {
                            "name": "approval_set_to_cancel",
                            "type": "object",
                            "string": _("Hủy phê duyệt"),
                            "invisible": f"{_BUTTON_FIELD_NAME} == '6'",
                            "confirm": _("Xác nhận hủy duyệt?"),
                        },
                    )
                )

        elif view_type == "search":
            search_nodes = arch.xpath("//search")
            if search_nodes:
                search_node = search_nodes[0]

                # Lấy thông tin field trạng thái từ cấu hình model
                model_info = (
                    self.env["ir.model"]
                    .sudo()
                    .search([("model", "=", self._name)], limit=1)
                )
                state_fld = (
                    model_info.state_field
                    if model_info and model_info.state_field
                    else "state"
                )
                state_val = (
                    model_info.state_approval
                    if model_info and model_info.state_approval
                    else "waiting"
                )

                # Chèn filter "Chờ phê duyệt" vào đầu Search View
                search_node.insert(
                    0,
                    etree.Element(
                        "filter",
                        {
                            "name": "filter_awaiting_my_approval",
                            "string": _("Chờ phê duyệt"),
                            "domain": f"[('{_current_approval_user_field}', 'in', [uid]), ('{state_fld}', '=', '{state_val}')]",
                        },
                    ),
                )

        # Chuyển etree trở lại dạng String để Odoo render
        res["arch"] = etree.tostring(arch, encoding="unicode")
        return res
