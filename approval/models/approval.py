# pylint: disable=too-many-nested-blocks
import logging
from markupsafe import Markup
from datetime import datetime, timedelta
from functools import partial
from odoo.fields import Domain
from odoo.exceptions import UserError
from odoo.tools.safe_eval import safe_eval
from odoo import _, api, fields, models, SUPERUSER_ID

_logger = logging.getLogger(__name__)

_BUTTON_FIELD_NAME = "x_approval_btn"
_current_approval_user_field = "x_current_approver_ids"

# Tên các hàm sẽ được gọi trước & sau khi hoàn thành duyệt phiếu
_ACTION_BEFORE_APPROVED = "action_before_approved"
_ACTION_AFTER_APPROVED = "action_after_approved"

# Tên các hàm sẽ được gọi trước & sau khi hoàn thành từ chối duyệt phiếu
_ACTION_BEFORE_REJECTED = "action_before_rejected"
_ACTION_AFTER_REJECTED = "action_after_rejected"


class Approve(models.Model):
    _name = "approval.approve"
    _description = "Approve"
    _order = "id asc"

    _sql_constraints = [
        ("record_unique", "unique(id)", "Đã tồn tại luồng duyệt cho bản ghi")
    ]

    pic_user_id = fields.Many2one("res.users", "PIC")
    record = fields.Char("Record")  # 'sale.order,1'
    action = fields.Selection(
        [
            ("create", "Create"),
            ("edit", "Edit"),
        ],
        "Action",
    )
    approval_template_id = fields.Many2one("approval.template", "Template")
    lines = fields.One2many("approval.approve.line", "master_id", "Lines", copy=False)
    done = fields.Boolean("Done?", compute="compute_done", store=True)
    approved = fields.Boolean("Approved?", compute="compute_done", store=True)
    active = fields.Boolean("Active", readonly=True, copy=False, default=True)

    def achieve_approval(self, record, unlink=False):
        """
        Khi hủy bản ghi, dọn dẹp hết các luồng duyệt gắn với bản ghi đó
        """
        if not isinstance(record, str):
            record = f"{record._name},{record.id}"
        approves = (
            self.sudo()
            .with_context(active_test=False)
            .search(
                [
                    ("record", "=", record),
                ]
            )
        )
        if unlink:
            approves.unlink()
        else:
            approves.write({"active": False})

    def action_on_approved(self, record):
        record = record.split(",")
        model_id = self.env["ir.model"].sudo().search([("model", "=", record[0])])
        if not model_id:
            return

        record_id = self.env[record[0]].browse(int(record[1]))

        # Sự kiện trước khi chuyển trạng thái
        if hasattr(record_id, _ACTION_BEFORE_APPROVED):
            getattr(record_id, _ACTION_BEFORE_APPROVED)()

        if not hasattr(record_id, _ACTION_BEFORE_APPROVED) and not hasattr(
            record_id, _ACTION_AFTER_APPROVED
        ):
            # Bỏ try except để nếu có lỗi dễ debug
            # try:
            record_id.with_context(approval_ignore_write_check=True).write(
                {model_id.state_field: model_id.state_approved}
            )
            # except:
            #     raise UserError(_('Không thể chuyển trạng thái bản ghi thành "Đã duyệt"'))

        # Sự kiện sau khi chuyển trạng thái
        if hasattr(record_id, _ACTION_AFTER_APPROVED):
            getattr(record_id, _ACTION_AFTER_APPROVED)()

    def action_on_rejected(self, record):
        record = record.split(",")
        model_id = self.env["ir.model"].sudo().search([("model", "=", record[0])])
        if not model_id:
            return

        record_id = self.env[record[0]].browse(int(record[1]))

        # Sự kiện trước khi chuyển trạng thái
        if hasattr(record_id, _ACTION_BEFORE_REJECTED):
            getattr(record_id, _ACTION_BEFORE_REJECTED)()

        if not hasattr(record_id, _ACTION_BEFORE_REJECTED) and not hasattr(
            record_id, _ACTION_AFTER_REJECTED
        ):
            try:
                record_id.with_context(approval_ignore_write_check=True).write(
                    {model_id.state_field: model_id.state_rejected}
                )
            except Exception as e:
                raise UserError(
                    _('Không thể chuyển trạng thái bản ghi thành "Từ chối"')
                ) from e

        # Sự kiện sau khi chuyển trạng thái
        if hasattr(record_id, _ACTION_AFTER_REJECTED):
            getattr(record_id, _ACTION_AFTER_REJECTED)()

    def _create_approval_progress(self, approve_id, record, model_name):
        """Helper method to create approval progress records"""
        approval_process_vals = []
        record_field = f"{model_name}_id"
        record_id = int(record[1])

        for approval_line in approve_id.lines:
            approval_process_vals.append(
                {
                    "approval_template_id": approve_id.approval_template_id.id,
                    "step_approval_id": approval_line.stage_id.id,
                    "approval_user_ids": [
                        (6, 0, approval_line.stage_id.lines.user_id.ids)
                    ],
                    "description": "Bước duyệt chưa bắt đầu",
                    record_field: record_id,
                }
            )

        if approval_process_vals:
            approval_process_vals[0].update(
                {
                    "progress_check": True,
                    "progress_status": "approving",
                    "description": "Bước duyệt hiện tại",
                }
            )

        return self.env["approval.progress"].sudo().create(approval_process_vals)

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        for approve_id in res:
            record = approve_id.record.split(",")
            record_id = self.env[record[0]].sudo().browse(int(record[1]))

            odoobot_id = self.env.ref("base.partner_root").id

            if approve_id.pic_user_id.partner_id:
                partner_id = approve_id.pic_user_id.partner_id.id

                # Bước 1: Tìm xem đã có kênh chat riêng (chat) giữa User hiện tại và người lập phiếu chưa
                # Kênh loại 'chat' trong Odoo là kênh giữa 2 người
                channel_pic = self.env["discuss.channel"].with_user(SUPERUSER_ID).search([
                    ('channel_type', '=', 'chat'),
                    ('channel_partner_ids', 'in', [partner_id])
                ], limit=1)

                # Bước 2: Nếu chưa có kênh chat, tiến hành tạo mới
                if not channel_pic:
                    channel_pic = self.env["discuss.channel"].with_user(SUPERUSER_ID).create({
                        'channel_type': 'chat',
                        'name': approve_id.pic_user_id.name,
                        'channel_partner_ids': [(4, partner_id)]
                    })

                # Bước 3: Bắn tin nhắn vào kênh
                channel_pic.message_post(
                    body=Markup(self._get_todo_message_body(record_id, approve_id)),
                    author_id=odoobot_id,
                )

                # Gửi tin cho người cần duyệt
            if approve_id.lines and approve_id.lines[0].stage_id.lines:
                for line in approve_id.lines[0].stage_id.lines:
                    approver_partner = line.user_id.partner_id
                    if approver_partner:
                        # Tìm kênh chat với người duyệt
                        channel_approver = self.env["discuss.channel"].with_user(SUPERUSER_ID).search([
                            ('channel_type', '=', 'chat'),
                            ('channel_partner_ids', 'in', [approver_partner.id])
                        ], limit=1)

                        if not channel_approver:
                            channel_approver = self.env["discuss.channel"].with_user(SUPERUSER_ID).create({
                                'channel_type': 'chat',
                                'name': line.user_id.name,
                                'channel_partner_ids': [(4, approver_partner.id)]
                            })

                        channel_approver.message_post(
                            body=Markup(self._get_todo_message_body(record_id, approve_id)),
                            author_id=self.env.user.partner_id.id,
                        )

            # tạo bản ghi tiến trình duyệt
            if record_id._name == "purchase.order":
                approval_process_vals = []
                for approval_line in approve_id.lines:
                    approval_process_vals.append(
                        {
                            "approval_template_id": approve_id.approval_template_id.id,
                            "step_approval_id": approval_line.stage_id.id,
                            "approval_user_ids": [
                                (6, 0, approval_line.stage_id.lines.user_id.ids)
                            ],
                            "description": "Bước duyệt chưa bắt đầu",
                            "purchase_id": int(record[1]),
                        }
                    )
                approval_process_vals[0].update(
                    {
                        "progress_check": True,
                        # 'approve_user_id': self.env.user.id,
                        "progress_status": "approving",
                        "description": "Bước duyệt hiện tại",
                    }
                )
                self.env["approval.progress"].sudo().create(approval_process_vals)

            if record_id._name == "staffing.plan":
                self._create_approval_progress(approve_id, record, "plan")

            if record_id._name == "staff.transfer":
                self._create_approval_progress(approve_id, record, "transfer")

            if record_id._name == "reward.discipline":
                self._create_approval_progress(approve_id, record, "reward")

            if record_id._name == "probationary.assessment":
                self._create_approval_progress(approve_id, record, "assessment")

            if record_id._name == "contract.extension":
                self._create_approval_progress(approve_id, record, "contract_extension")

            if record_id._name == "resignation.letter":
                self._create_approval_progress(approve_id, record, "letter")

            if record_id._name == "probationary.management":
                self._create_approval_progress(approve_id, record, "management")

            if record_id._name == "challenge.employee":
                self._create_approval_progress(approve_id, record, "challenge_employee")

            if record_id._name == "challenge.management":
                self._create_approval_progress(
                    approve_id, record, "challenge_management"
                )

            if record_id._name == "hr.attendance.explanation":
                self._create_approval_progress(
                    approve_id, record, "attendance_explanation"
                )

            if record_id._name == "welfare.management":
                self._create_approval_progress(approve_id, record, "welfare_management")

            if record_id._name == "hr.leave":
                self._create_approval_progress(approve_id, record, "hr_leave")

        return res

    def send_email_noti_approve(self, record_id, user_email_to, approve_rec):
        mail_servers = (
            self.env["ir.mail_server"].sudo().search([], order="sequence, id", limit=1)
        )

        record_title = (
            record_id.name
            if "name" in record_id._fields
            else record_id.ref
            if "ref" in record_id._fields
            else ""
        )
        self.env["mail.mail"].sudo().create(
            {
                "subject": _("Bạn có tài liệu %s cần phê duyệt", record_title),
                "author_id": self.env.user.partner_id.id,
                "email_from": mail_servers.smtp_user,
                "email_to": user_email_to.company_id.email_formatted
                or user_email_to.email_formatted,
                # 'body_html': ('<div>Bạn có tài liệu %s cần phê duyệt</div><div>Hãy kiểm tra theo link dưới đây</div> <br> <url>&s</url>', record_id.name, link),
                "body_html": self._get_todo_message_body(record_id, approve_rec),
            }
        )

        # return mail_notification_approve.send()

    def _clear_approval_activities(self, record_id, user_ids=None):
        """
        Xóa hoặc đánh dấu hoàn thành các Todo liên quan đến phê duyệt của bản ghi
        :param user_ids: Nếu truyền vào list IDs, chỉ xóa Todo của những user đó.
                         Nếu None, xóa tất cả Todo liên quan đến model/res_id này.
        """
        activity_type_todo = self.env.ref(
            "mail.mail_activity_data_todo", raise_if_not_found=False
        )
        domain = [
            ("res_model", "=", record_id._name),
            ("res_id", "=", record_id.id),
            (
                "activity_type_id",
                "=",
                activity_type_todo.id if activity_type_todo else False,
            ),
        ]
        if user_ids:
            domain.append(("user_id", "in", user_ids))
        activities = self.env["mail.activity"].sudo().search(domain)
        if activities:
            activities.action_feedback(feedback=_("Đã xử lý thông qua luồng phê duyệt"))

    def approval_submit(self, record_id):
        """
        Xử lý nút gửi duyệt bản ghi
        Logic:
            - nếu có rule duyệt và chưa có bản ghi duyệt
                - nếu khớp điều kiện lúc tạo thì tạo luồng duyệt
        """
        self._clear_approval_activities(record_id)
        # hủy duyệt các bước duyệt hiện tại cũ
        for progress in record_id.x_approval_progress_ids:
            if progress.progress_check:
                progress.write(
                    {
                        "progress_check": False,
                        "description": "Hủy duyệt",
                    }
                )

        templates = (
            self.env["approval.template"]
            .sudo()
            .search(
                [("model_name", "=", record_id._name), ("create_check", "=", True)],
                order="create_date asc",
            )
        )

        model_id = self.env["ir.model"].sudo().search([("model", "=", record_id._name)])
        if not model_id:
            return

        for template_id in templates:
            # Nếu không nằm trong list user bị hạn chế thì bỏ qua
            if self.env.uid not in template_id.originators.mapped("user_id").ids:
                continue

            # Check điều kiện bản ghi, nếu không khớp thì bỏ qua
            if template_id.create_condition:
                domain = safe_eval(template_id.create_domain)
                domain = Domain.and_([domain, [("id", "=", record_id.id)]])
                count = self.env[record_id._name].sudo().search_count(domain)
                if not count:
                    continue

            if not template_id.stages:
                raise UserError(_("Không có bước duyệt nào trong luồng duyệt"))

            # Tạo bản ghi phê duyệt
            vals = {
                "record": f"{record_id._name},{record_id.id}",
                "action": "create",
                "pic_user_id": record_id.create_uid.id,
                "approval_template_id": template_id.id,
                "lines": [
                    (
                        0,
                        0,
                        {
                            "stage_id": x.stage_id.id,
                        },
                    )
                    for x in template_id.stages
                ],
            }
            approve_rec = self.env["approval.approve"].sudo().create(vals)

            # Sửa trạng thái bản ghi sang chờ duyệt
            # Bỏ try except để nếu có lỗi dễ debug
            # try:
            des_vals = {model_id.state_field: model_id.state_approval}
            # ghi nhận lại người phê duyệt ở step hiện tại vào bản ghi đích, với mục đích lọc view các bản ghi cần phê duyệt
            line_approving = approve_rec.lines.search(
                [("approved", "=", False), ("master_id", "=", approve_rec.id)],
                order="id ASC",
                limit=1,
            )

            if line_approving:
                if _current_approval_user_field in record_id._fields:
                    des_vals.update(
                        {
                            _current_approval_user_field: [
                                (6, 0, line_approving.stage_id.lines.user_id.ids)
                            ]
                        }
                    )
                if "x_current_stage_id" in record_id._fields:
                    des_vals.update({"x_current_stage_id": line_approving.stage_id.id})

                # TẠO TODO ACTIVITY CHO NGƯỜI DUYỆT TIẾP THEO
                # Lấy danh sách users thuộc stage hiện tại
                approver_users = line_approving.stage_id.lines.mapped("user_id")

                activity_type = self.env.ref(
                    "mail.mail_activity_data_todo", raise_if_not_found=False
                )

                for user in approver_users:
                    if user:
                        record_id.with_context(
                            mail_activity_quick_update=True
                        ).activity_schedule(
                            activity_type_id=activity_type.id
                            if activity_type
                            else False,
                            summary=_("Phê duyệt tài liệu: %s")
                            % (record_id.display_name or record_id.name),
                            note=_(
                                "Bạn có một yêu cầu phê duyệt mới từ %s. Vui lòng kiểm tra và xử lý."
                            )
                            % (self.env.user.name),
                            user_id=user.id,
                            date_deadline=fields.Date.today(),  # Hạn duyệt là trong ngày hôm nay
                        )
                # if 'x_approval_progress_ids' in record_id._fields:
                #     current_approval_progress = record_id.x_approval_progress_ids.filtered(lambda x: x.step_approval_id.id == line_approving.stage_id.id)
                #     if current_approval_progress:
                #         current_approval_progress.write({
                #             'progress_check': True,
                #             'description': 'Bước duyệt hiện tại',
                #         })
            record_id.with_context(approval_ignore_write_check=True).write(des_vals)

            #     gửi email cho người phê duyệt tiếp theo
            # try:
            #     for line_stage in line_approving.stage_id.lines:
            #         self.send_email_noti_approve(record_id, line_stage.user_id, approve_rec)
            # web_base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
            # action = {'res_model': record_id._name,
            #           'type': 'ir.actions.act_window',
            #           'view_mode': 'form',
            #           'res_id': record_id.id,
            #           'target': 'new',
            #           'context': dict(self.env.context)
            #           }

            # link = """{}/web#id={}&view_type=form&model={}""".format(web_base_url, record_id.id,
            #                                                          record_id._name)

            # mail_notification_approve = self.env['mail.mail'].sudo().create({
            #     'subject': _('Bạn có tài liệu %s cần phê duyệt', record_id.name),
            #     'author_id': self.env.user.partner_id.id,
            #     'email_from': self.env.user.company_id.email_formatted or self.env.user.email_formatted,
            #     'email_to': line_stage.user_id.company_id.email_formatted or line_stage.user_id.email_formatted,
            #     # 'body_html': ('<div>Bạn có tài liệu %s cần phê duyệt</div><div>Hãy kiểm tra theo link dưới đây</div> <br> <url>&s</url>', record_id.name, link),
            #     'body_html': self._get_todo_message_body(record_id, approve_rec),
            # })
            # mail_notification_approve.send()
            # except Exception as e:
            #     raise UserError(_('Không thể gửi mail cho người phê duyệt"')) from e

            # except:
            #     raise UserError(_('Không thể chuyển trạng thái bản ghi thành "Chờ duyệt"'))
            return

        # Nếu không có template nào, chuyển sang 'đã duyệt'
        # -> Nếu không có template nào, show cảnh báo

        raise UserError(
            _(
                "Bạn chưa được thiết lập trong luồng duyệt nào, vui lòng liên hệ Quản trị viên"
            )
        )
        # try:
        # if not templates
        # record_id.with_context(approval_ignore_write_check=True).write({
        #     model_id.state_field: model_id.state_approved
        # })
        # except:
        #     raise UserError(_('Không thể chuyển trạng thái bản ghi thành "Đã duyệt"'))

    def approval_accept(self, record_id):
        """
        Xử lý nút duyệt bản ghi
        Logic:
            - tương tự logic hiện/ẩn nút duyệt
            - cập nhật người duyệt, số lần duyệt
        """
        approve_id = self.sudo().search(
            [
                ("record", "=", f"{record_id._name},{record_id.id}"),
                ("done", "!=", True),
            ],
            order="id desc",
            limit=1,
        )
        if approve_id:
            odoobot_id = self.env.ref("base.partner_root").id
            next_stage = False
            for line in approve_id.lines:
                if not line.approved and not line.rejected:
                    if self._uid not in line.approval_approved_users.ids:
                        if self._uid not in line.stage_id.lines.mapped("user_id").ids:
                            raise UserError(
                                "Tài khoản của bạn không được phân quyền phê duyệt bản ghi này"
                            )

                        vals = {
                            "approval_approved": min(
                                line.stage_id.no_of_author, line.approval_approved + 1
                            ),
                            "approval_approved_users": [(4, self._uid)],
                        }
                        if self._uid in line.approval_rejected_users.ids:
                            vals.update(
                                {
                                    "approval_rejected": max(
                                        0, line.approval_rejected - 1
                                    ),
                                    "approval_rejected_users": [(3, self._uid)],
                                }
                            )
                        line.write(vals)

                        # Gửi tin nhắn cho người lập phiếu (Sửa cho Odoo 19)
                        if approve_id.pic_user_id.partner_id:
                            partner_id = approve_id.pic_user_id.partner_id.id
                            channel_pic = self.env["discuss.channel"].with_user(SUPERUSER_ID).search([
                                ('channel_type', '=', 'chat'),
                                ('channel_partner_ids', 'in', [partner_id])
                            ], limit=1)

                            if not channel_pic:
                                channel_pic = self.env["discuss.channel"].with_user(SUPERUSER_ID).create({
                                    'channel_type': 'chat',
                                    'name': approve_id.pic_user_id.name,
                                    'channel_partner_ids': [(4, partner_id)]
                                })

                            channel_pic.message_post(
                                body=Markup(
                                    self._get_notify_message_body(record_id, approve_id)
                                ),
                                author_id=odoobot_id,
                            )

                        # Ghi log
                        if hasattr(record_id, "message_post"):
                            body = _("%s đã phê duyệt") % self.env.user.name
                            record_id.message_post(body=body)

                            # Nếu cấp duyệt này xong => gửi thông báo cho người duyệt ở cấp tiếp theo
                            if line.approved:
                                next_stage = True
                                remaining_users = line.stage_id.lines.mapped("user_id").ids
                                self._clear_approval_activities(
                                    record_id, user_ids=remaining_users
                                )

                                des_vals = {}
                                # Xóa toàn bộ người duyệt nếu phê duyệt xong
                                if _current_approval_user_field in record_id._fields:
                                    des_vals = {_current_approval_user_field: False}
                                if self.env.user.id in line.stage_id.lines.user_id.ids:
                                    if "x_current_stage_id" in record_id._fields:
                                        des_vals.update({"x_current_stage_id": False})
                                    if "x_approval_progress_ids" in record_id._fields:
                                        filter_func = partial(
                                            lambda x, stage_id: (
                                                    x.step_approval_id.id == stage_id
                                                    and x.progress_status != "rejected"
                                            ),
                                            stage_id=line.stage_id.id,
                                        )
                                        current_approval_progress = (
                                            record_id.x_approval_progress_ids.filtered(
                                                filter_func
                                            )
                                        )

                                        if current_approval_progress:
                                            current_approval_progress.write(
                                                {
                                                    "progress_check": False,
                                                    "progress_status": "approved",
                                                    "approve_user_id": self.env.user.id,
                                                    "description": "Đã duyệt",
                                                }
                                            )

                                    if des_vals:
                                        record_id.with_context(
                                            approval_ignore_write_check=True
                                        ).write(des_vals)

                    # Break tại đây để không xét cấp duyệt tiếp theo nếu cấp duyệt hiện tại chưa xong
                    break

            if next_stage:
                # ghi nhận lại người phê duyệt ở step hiện tại vào bản ghi đích, với mục đích lọc view các bản ghi cần phê duyệt
                line_approving = approve_id.lines.search(
                    [("approved", "=", False), ("master_id", "=", approve_id.id)],
                    order="id ASC",
                    limit=1,
                )
                if line_approving:
                    # new_approver_users = line_approving.stage_id.lines.mapped('user_id')
                    # self._clear_approval_activities(record_id, user_ids=new_approver_users.ids)
                    if _current_approval_user_field in record_id._fields:
                        des_vals = {
                            _current_approval_user_field: [
                                (6, 0, line_approving.stage_id.lines.user_id.ids)
                            ]
                        }
                    if "x_current_stage_id" in record_id._fields:
                        des_vals.update(
                            {"x_current_stage_id": line_approving.stage_id.id}
                        )
                    if "x_approval_progress_ids" in record_id._fields:
                        current_approval_progress = (
                            record_id.x_approval_progress_ids.filtered(
                                lambda x: (
                                    x.step_approval_id.id == line_approving.stage_id.id
                                    and x.progress_status != "rejected"
                                )
                            )
                        )
                        if current_approval_progress:
                            current_approval_progress.write(
                                {
                                    "progress_check": True,
                                    "progress_status": "approving",
                                    # 'approve_user_id': self.env.user.id,
                                    "description": "Bước duyệt hiện tại",
                                }
                            )

                    record_id.with_context(approval_ignore_write_check=True).write(
                        des_vals
                    )

                    # CHỈ TẠO THÊM TODO MỚI (KHÔNG QUAN TÂM CÁI CŨ)
                    approver_users = line_approving.stage_id.lines.mapped("user_id")
                    activity_type = self.env.ref(
                        "mail.mail_activity_data_todo", raise_if_not_found=False
                    )

                    for user in approver_users:
                        if user:
                            # Dùng sudo() để đảm bảo tạo được activity kể cả khi user hiện tại bị giới hạn quyền
                            record_id.sudo().with_context(
                                mail_activity_quick_update=True
                            ).activity_schedule(
                                activity_type_id=activity_type.id
                                if activity_type
                                else False,
                                summary=_("Yêu cầu phê duyệt cấp tiếp: %s")
                                % (record_id.display_name or record_id.name),
                                note=_(
                                    "Vui lòng kiểm tra và phê duyệt tài liệu này (Cấp duyệt: %s)."
                                )
                                % (line_approving.stage_id.name),
                                user_id=user.id,
                                date_deadline=fields.Date.today(),
                            )
                    # gửi mail yc duyệt
                    # for line_stage in line_approving.stage_id.lines:
                    #     self.send_email_noti_approve(record_id, line_stage.user_id, approve_id)
                for line in approve_id.lines:
                    if line.approved:
                        continue

                    for _line in line.stage_id.lines:
                        next_approver_partner = _line.user_id.partner_id
                        if next_approver_partner:
                            channel_next = self.env["discuss.channel"].with_user(SUPERUSER_ID).search([
                                ('channel_type', '=', 'chat'),
                                ('channel_partner_ids', 'in', [next_approver_partner.id])
                            ], limit=1)

                            if not channel_next:
                                channel_next = self.env["discuss.channel"].with_user(SUPERUSER_ID).create({
                                    'channel_type': 'chat',
                                    'name': _line.user_id.name,
                                    'channel_partner_ids': [(4, next_approver_partner.id)]
                                })

                            channel_next.message_post(
                                body=Markup(
                                    self._get_todo_message_body(record_id, approve_id)
                                ),
                                author_id=odoobot_id,
                            )
        else:
            raise UserError(
                "Không tìm thấy luồng phê duyệt nào cho bản ghi này. Hãy thử tải lại trang"
            )

    def approval_reject(self, record, reason=False, approve_id=None):
        """
        Xử lý nút từ chối bản ghi
        Logic:
            - tương tự logic hiện/ẩn nút duyệt
            - cập nhật người từ chối, số lần từ chối
        """
        approve_id = (
            self.env["approval.approve"].sudo().browse(approve_id)
            if approve_id
            else None
        )
        if not approve_id:
            approve_id = self.sudo().search(
                [("record", "=", f"{record._name},{record.id}"), ("done", "!=", True)],
                order="create_date desc",
                limit=1,
            )
        if approve_id:
            self._clear_approval_activities(record)
            for line in approve_id.lines:
                if not line.approved and not line.rejected:
                    if self._uid not in line.approval_rejected_users.ids:
                        if self._uid not in line.stage_id.lines.mapped("user_id").ids:
                            raise UserError(
                                "Tài khoản của bạn không được phân quyền phê duyệt bản ghi này"
                            )
                        if reason and "reject_reason" in record._fields:
                            record.write({"reject_reason": reason})

                        vals = {
                            "approval_rejected": max(0, line.approval_rejected + 1),
                            "approval_rejected_users": [(4, self._uid)],
                        }
                        if self._uid in line.approval_approved_users.ids:
                            vals.update(
                                {
                                    "approval_approved": min(
                                        line.stage_id.no_of_author,
                                        line.approval_approved - 1,
                                    ),
                                    "approval_approved_users": [(3, self._uid)],
                                }
                            )
                        line.write(vals)
                        if "x_approval_progress_ids" in record._fields:
                            current_approval_progress = record.x_approval_progress_ids
                            if current_approval_progress:
                                current_approval_progress.write(
                                    {
                                        "progress_check": False,
                                        "progress_status": "rejected",
                                        "description": "Hủy duyệt",
                                    }
                                )

                        # Gửi tin nhắn cho người lập phiếu
                        if approve_id.pic_user_id.partner_id:
                            odoobot_id = self.env.ref("base.partner_root").id
                            partner_id = approve_id.pic_user_id.partner_id.id

                            channel_pic = self.env["discuss.channel"].with_user(SUPERUSER_ID).search([
                                ('channel_type', '=', 'chat'),
                                ('channel_partner_ids', 'in', [partner_id])
                            ], limit=1)

                            if not channel_pic:
                                channel_pic = self.env["discuss.channel"].with_user(SUPERUSER_ID).create({
                                    'channel_type': 'chat',
                                    'name': approve_id.pic_user_id.name,
                                    'channel_partner_ids': [(4, partner_id)]
                                })

                            channel_pic.message_post(
                                body=Markup(
                                    self._get_notify_message_body(
                                        record, approve_id, is_accept=False
                                    )
                                ),
                                author_id=odoobot_id,
                            )

                        # Ghi log
                        if hasattr(record, "message_post"):
                            body = _("%s đã từ chối duyệt") % self.env.user.name
                            record.message_post(body=body)

                    # Break tại đây để không xét cấp duyệt tiếp theo nếu cấp duyệt hiện tại chưa xong
                    break
        else:
            raise UserError(
                "Không tìm thấy luồng phê duyệt nào cho bản ghi này. Hãy thử tải lại trang"
            )

    def approval_revert(self, record_id):
        """
        Xử lý nút hoàn duyệt
        Logic:
        """
        approve_id = self.sudo().search(
            [
                ("record", "=", f"{record_id._name},{record_id.id}"),
                ("done", "!=", True),
            ],
            limit=1,
        )
        if approve_id:
            for line in approve_id.lines:
                if not line.approved and not line.rejected:
                    if (
                        self._uid in line.approval_rejected_users.ids
                        or self._uid in line.approval_approved_users.ids
                    ):
                        if self._uid not in line.stage_id.lines.mapped("user_id").ids:
                            raise UserError(
                                "Tài khoản của bạn không được phân quyền phê duyệt bản ghi này"
                            )

                        vals = {}
                        if self._uid in line.approval_approved_users.ids:
                            vals.update(
                                {
                                    "approval_approved": min(
                                        line.stage_id.no_of_author,
                                        line.approval_approved - 1,
                                    ),
                                    "approval_approved_users": [(3, self._uid)],
                                }
                            )
                        if self._uid in line.approval_rejected_users.ids:
                            vals.update(
                                {
                                    "approval_rejected": max(
                                        0, line.approval_rejected - 1
                                    ),
                                    "approval_rejected_users": [(3, self._uid)],
                                }
                            )
                        line.write(vals)

                        # Gửi tin nhắn cho người lập phiếu
                        # odoobot_id = self.env.ref("base.partner_root").id
                        # channel_id = self.env['discuss.channel'].with_user(SUPERUSER_ID).channel_get(partners_to=[approve_id.pic_user_id.partner_id.id])
                        # channel_id.message_post(body=Markup(self._get_notify_message_body(record, approve_id, is_accept=False)), author_id=odoobot_id)

                        # Ghi log
                        if hasattr(record_id, "message_post"):
                            body = _("%s đã hoàn duyệt") % self.env.user.name
                            record_id.message_post(body=body)

                    # Break tại đây để không xét cấp duyệt tiếp theo nếu cấp duyệt hiện tại chưa xong
                    break
        else:
            raise UserError(
                "Không tìm thấy luồng phê duyệt nào cho bản ghi này. Hãy thử tải lại trang"
            )

    def approval_set_to_draft(self, record_id):
        """
        Xử lý nút đưa về nháp
        Logic: cho phép đưa về nháp với đơn từ chối
        """
        # approve_id = self.sudo().search([
        #     ('record', '=', '%s,%s' % (record_id._name, record_id.id)),
        #     ('done', '!=', True)
        # ], limit=1)

        model_id = self.env["ir.model"].sudo().search([("model", "=", record_id._name)])
        if not model_id:
            return

        # if approve_id:
        #     for line in approve_id.lines:
        #         if not line.approved and not line.rejected:
        #             if self._uid in line.approval_rejected_users.ids or self._uid in line.approval_approved_users.ids:
        #                 if self._uid not in line.stage_id.lines.mapped('user_id').ids:
        #                     raise UserError('Tài khoản của bạn không được phân quyền phê duyệt bản ghi này')
        #
        #                 vals = {
        #                     'approval_approved_users': False,
        #                     'approval_rejected_users': False,
        #                     'approval_approved': 0,
        #                     'approval_rejected': 0,
        #                 }
        # if self._uid in line.approval_approved_users.ids:
        #     vals.update({
        #         'approval_approved': min(line.stage_id.no_of_author, line.approval_approved - 1),
        #         'approval_approved_users': [(3, self._uid)]
        #     })
        # if self._uid in line.approval_rejected_users.ids:
        #     vals.update({
        #         'approval_rejected': max(0, line.approval_rejected - 1),
        #         'approval_rejected_users': [(3, self._uid)],
        #     })
        # line.write(vals)

        # Gửi tin nhắn cho người lập phiếu
        # odoobot_id = self.env.ref("base.partner_root").id
        # channel_id = self.env['discuss.channel'].with_user(SUPERUSER_ID).channel_get(partners_to=[approve_id.pic_user_id.partner_id.id])
        # channel_id.message_post(body=Markup(self._get_notify_message_body(record, approve_id, is_accept=False)), author_id=odoobot_id)

        # Sửa trạng thái bản ghi sang trạng thái nháp
        try:
            des_vals = {model_id.state_field: model_id.state_draft}
            record_id.with_context(approval_ignore_write_check=True).write(des_vals)
        except Exception as e:
            raise UserError(
                _('Không thể chuyển trạng thái bản ghi thành "Nháp"')
            ) from e

            # Ghi log
        if hasattr(record_id, "message_post"):
            body = _("%s đã chuyển về nháp") % self.env.user.name
            record_id.message_post(body=body)

        # else:
        #     raise UserError('Không tìm thấy luồng phê duyệt nào cho bản ghi này. Hãy thử tải lại trang')

    def approval_set_to_cancel(self, record_id):
        """
        Xử lý nút hủy
        Logic: cho phép đưa về hủy khi đã duyệt
        """
        model_id = self.env["ir.model"].sudo().search([("model", "=", record_id._name)])
        if not model_id:
            return

        approve_id = self.sudo().search(
            [
                ("record", "=", f"{record_id._name},{record_id.id}"),
                ("done", "!=", True),
            ],
            limit=1,
        )
        if approve_id:
            for line in approve_id.lines:
                line.approval_approved = 0

            # Sửa trạng thái bản ghi sang trạng thái nháp
        try:
            des_vals = {model_id.state_field: model_id.state_cancel}
            record_id.with_context(approval_ignore_write_check=True).write(des_vals)
        except Exception as e:
            raise UserError(_('Không thể chuyển trạng thái bản ghi thành "Hủy"')) from e

            # Ghi log
        if hasattr(record_id, "message_post"):
            body = _("%s đã chuyển về cancel") % self.env.user.name
            record_id.message_post(body=body)

        # else:
        #     raise UserError('Không tìm thấy luồng phê duyệt nào cho bản ghi này. Hãy thử tải lại trang')

    def _get_notify_message_body(self, record_id, approve_id, is_accept=True):
        template_id = approve_id.approval_template_id
        return """Có {} {} đã {}<br/>
        {}: {}<br/>
        Thời điểm: {}<br/>
        Xem chứng từ: <a href="/web#id={}&model={}&view_type=form">{}</a><br/>
        Luồng duyệt áp dụng: <a href="/web#id={}&model={}&view_type=form">{}</a><br/>
        ============================
        """.format(
            approve_id.approval_template_id.model_id.name,
            _("tạo mới") if approve_id.action == "create" else _("chỉnh sửa"),
            _("được phê duyệt") if is_accept else _("bị từ chối"),
            _("Người duyệt") if is_accept else _("Người từ chối"),
            self.env.user.partner_id.name,
            (datetime.now() + timedelta(hours=7)).strftime("%d-%m-%Y %H:%M:%S"),
            # record_id._get_html_link(),
            record_id.id,
            record_id._name,
            record_id.name_search()[0][1],
            # template_id._get_html_link(),
            template_id.id,
            template_id.display_name,
            template_id.name,
        )

    def _get_todo_message_body(self, record_id, approve_id):
        template_id = approve_id.approval_template_id
        return """Có {} {} cần phê duyệt<br/>
        {}: {}<br/>
        Thời điểm: {}<br/>
        Xem chứng từ: <a href="/web#id={}&model={}&view_type=form">{}</a><br/>
        Luồng duyệt áp dụng: <a href="/web#id={}&model={}&view_type=form">{}</a><br/>
        ============================
        """.format(
            template_id.model_id.name,
            _("tạo mới") if approve_id.action == "create" else _("chỉnh sửa"),
            # _('Người tạo') if approve_id.action == 'create' else _('Người chỉnh sửa'),
            _("Người tạo"),
            record_id.create_uid.partner_id.name,
            (datetime.now() + timedelta(hours=7)).strftime("%d-%m-%Y %H:%M:%S"),
            # record_id._get_html_link(),
            record_id.id,
            record_id._name,
            record_id.name_search()[0][1],
            # template_id._get_html_link(),
            template_id.id,
            template_id._name,
            template_id.name,
        )

    def _compute_approval_btn(self, record):
        """
        Tính toán giá trị cho field hiện/ẩn các nút duyệt cho bản ghi
        Trả về:
            1 nếu cần hiện nút duyệt + từ chối
            2 nếu cần hiện nút duyệt
            3 nếu cần hiện nút từ chối
            4 nếu cần hiện nút gửi
            0 nếu cần ẩn nút

            5 nếu cần hiện nút chuyển về nháp
        """
        model_id = self.env["ir.model"].sudo().search([("model", "=", record._name)])
        if not model_id:
            return 0
        approve_id = self.sudo().search(
            [("record", "=", f"{record._name},{record.id}")],
            order="create_date desc",
            limit=1,
        )

        # Nếu phiếu đang ở trạng thái từ chối hoặc cancel hiện nút đưa về nháp
        if getattr(record, model_id.state_field) in [model_id.state_rejected]:
            # if self._uid == record.write_uid.id and getattr(record, model_id.state_field) == model_id.state_rejected:
            return 5

        # Nếu phiếu đang ở trạng thái đã phê duyệt hiện nút hủy
        # if getattr(record, model_id.state_field) == model_id.state_approved and model_id.state_cancel:
        #     # if self._uid == record.write_uid.id and getattr(record, model_id.state_field) == model_id.state_rejected:
        #     return 6

        # Thêm luồng mới, ở trạng thái đã duyệt hiện nút dự thảo cho group_system để đưa về dự thảo trình duyệt lại
        if getattr(record, model_id.state_field) == model_id.state_draft:
            templates = (
                self.env["approval.template"]
                .sudo()
                .search_count(
                    [
                        ("model_name", "=", record._name),
                        ("create_check", "=", True),
                        ("active", "=", True),
                    ]
                )
            )
            if templates:
                return 4

        # Nếu chưa từng chạy luồng duyệt nào & tồn tại rule duyệt & là phiếu nháp
        if (
            self._uid == record.create_uid.id
            and getattr(record, model_id.state_field) == model_id.state_draft
        ):
            templates = (
                self.env["approval.template"]
                .sudo()
                .search_count(
                    [
                        ("model_name", "=", record._name),
                        ("create_check", "=", True),
                        ("active", "=", True),
                    ]
                )
            )
            if templates:
                return 4

        if approve_id:
            if not approve_id.done:
                # hiển thị nut hủy nếu đã duyệt và không có cấp duyệt nào khác
                line_approved = approve_id.lines.filtered(lambda x: x.approved)
                other_line = approve_id.lines.filtered(
                    lambda x: x.id not in line_approved.ids
                )
                if (
                    self._uid in line_approved.approval_approved_users.ids
                    and self._uid not in other_line.stage_id.lines.mapped("user_id").ids
                ):
                    # Nếu users đã duyệt hiện nút hủy
                    return 6

                for line in approve_id.lines:
                    # Bỏ qua các cấp duyệt đã hoàn thành
                    if line.approved or line.rejected:
                        continue

                    if self._uid in line.stage_id.lines.mapped("user_id").ids:
                        # Chưa duyệt & chưa từ chối
                        if (
                            self._uid not in line.approval_approved_users.ids
                            and self._uid not in line.approval_rejected_users.ids
                        ):
                            return 1
                        # Đã từ chối
                        # Nếu đã từ chối & tồn tại rule duyệt & là phiếu nháp -> duyệt lại
                        if self._uid == record.create_uid.id:
                            templates = (
                                self.env["approval.template"]
                                .sudo()
                                .search_count(
                                    [
                                        ("model_name", "=", record._name),
                                        ("create_check", "=", True),
                                        ("active", "=", True),
                                    ]
                                )
                            )
                            if (
                                templates
                                and getattr(record, model_id.state_field)
                                == model_id.state_draft
                            ):
                                return 4
                            if (
                                templates
                                and getattr(record, model_id.state_field)
                                == model_id.state_approval
                            ):
                                return 1

                            # return 2
                        # Đã duyệt
                        if (
                            self._uid in line.approval_approved_users.ids
                            and self._uid
                            not in other_line.stage_id.lines.mapped("user_id").ids
                        ):
                            return 3

                    # Break tại đây để không xét cấp duyệt tiếp theo nếu cấp duyệt hiện tại chưa xong
                    break
            else:
                return 0
        # else:

        return 0

    @api.depends("lines.approval_approved", "lines.approval_rejected")
    def compute_done(self):
        for r in self:
            r.done = all(x.rejected or x.approved for x in r.lines)
            r.approved = all(x.approved for x in r.lines)

            # Khi việc phê duyệt hoàn thành, chuyển trạng thái
            if r.done:
                if r.approved:
                    self.action_on_approved(r.record)
                else:
                    self.action_on_rejected(r.record)
                self.achieve_approval(r.record)


class ApproveLine(models.Model):
    _name = "approval.approve.line"
    _description = "Approve details"
    _order = "id asc"

    active = fields.Boolean("Active", readonly=True, copy=False, default=True)
    master_id = fields.Many2one("approval.approve", "Master ID")
    stage_id = fields.Many2one("approval.stage", "Stage")
    approved = fields.Boolean(
        "Approved?", compute="compute_approved", store=True, copy=False
    )
    rejected = fields.Boolean(
        "Rejected?", compute="compute_rejected", store=True, copy=False
    )

    approval_approved = fields.Integer("Approved count")
    approval_approved_users = fields.Many2many(
        "res.users",
        "approval_approved_users",
        "approve_line_id",
        "user_id",
        "Approved users",
    )
    approval_rejected = fields.Integer("Rejected count")
    approval_rejected_users = fields.Many2many(
        "res.users",
        "approval_rejected_users",
        "approve_line_id",
        "user_id",
        "Rejected users",
    )

    @api.depends("approval_approved")
    def compute_approved(self):
        for r in self:
            r.approved = r.approval_approved >= r.stage_id.no_of_approve

    @api.depends("approval_rejected")
    def compute_rejected(self):
        for r in self:
            count_decided = len(r.approval_approved_users) + len(
                r.approval_rejected_users
            )
            r.rejected = (
                r.approval_rejected >= r.stage_id.no_of_reject
                or r.stage_id.no_of_author <= count_decided
            )
            if r.rejected:
                self.env["approval.approve"].action_on_rejected(r.master_id.record)
