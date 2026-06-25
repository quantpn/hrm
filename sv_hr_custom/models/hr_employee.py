from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
import re
from datetime import date
from odoo.exceptions import UserError
import requests

import logging

_logger = logging.getLogger(__name__)


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    child_family_ids = fields.One2many(
        "hr.family.child", "employee_id", string="Thông tin người phụ thuộc"
    )
    count_child = fields.Integer(
        "Số người phụ thuộc", compute="compute_count_child", store=True
    )
    sv_social_insurance_id = fields.Many2one(
        "sv.social.insurance",
        string="Mã phiếu BHXH",
        store=True,
        domain="[('employee_id', '=', id)]",
    )
    insurance_code = fields.Char(
        related="sv_social_insurance_id.insurance_code", string="Số sổ BHXH", store=True
    )
    insurance_join_date = fields.Date(
        related="sv_social_insurance_id.insurance_join_date",
        string="Ngày bắt đầu tham gia bảo hiểm",
    )
    registered_hospital_id = fields.Many2one(
        "hospital.category",
        related="sv_social_insurance_id.registered_hospital_id",
        string="Nơi đăng ký khám chữa bệnh",
    )
    insurance_status = fields.Selection(
        [
            ("paying", "Đang tham gia"),
            ("not_participated", "Chưa tham gia"),
            ("maternity_leave", "Nghỉ thai sản"),
            ("sick_leave", "Nghỉ ốm"),
            ("on_policy_leave", "Nghỉ KL"),
            ("quit", "Nghỉ hẳn"),
        ],
        string="Trạng thái bảo hiểm",
    )
    return_status = fields.Selection(
        related="sv_social_insurance_id.return_status", string="Trạng thái trả sổ"
    )
    return_date = fields.Date(
        related="sv_social_insurance_id.return_date", string="Ngày trả"
    )
    return_file = fields.Binary(
        related="sv_social_insurance_id.return_file", string="Đính kèm file"
    )
    sv_social_insurance_attachment_ids = fields.One2many(
        "sv.social.insurance.attachment", "employee_id"
    )
    sv_social_insurance_ids = fields.One2many("sv.social.insurance", "employee_id")

    insurance_join_date_other = fields.Date(string="Tháng tham gia BHXH")
    insurance_other_name = fields.Char("Tên loại BH sức khỏe")
    insurance_other_status = fields.Selection(
        [("join", "Đang tham gia"), ("not_join", "Chưa tham gia")],
        default="not_join",
        string="Tình trạng tham gia",
    )
    insurance_other_object = fields.Selection(
        [
            ("eligible", "Đủ điều kiện"),
            ("not_eligible", "Chưa đủ điều kiện"),
            ("voluntary", "Tự nguyện đóng"),
        ],
        string="Đối tượng tham gia",
    )
    insurance_other_package_int = fields.Integer(string="Gói tham gia")
    insurance_other_start = fields.Date("Thời gian bắt đầu")
    insurance_other_end = fields.Date("Thời gian kết thúc")
    relative_ids = fields.One2many(
        "insurance.other.relative", "employee_id", "Người thân tham gia"
    )

    reward_discipline = fields.One2many(
        "reward.discipline", "employee_id", string="Khen thưởng kỷ luật"
    )
    working_process_ids = fields.One2many(
        "working.process", "employee_id", string="Quá trình làm việc"
    )
    work_status_history_ids = fields.One2many(
        "work.status.history", "employee_id", string="Lịch sử tình trạng nhân viên"
    )
    off_process_ids = fields.One2many(
        "off.process", "employee_id", string="Quá trình nghỉ"
    )
    hr_asset_ids = fields.One2many(
        "hr.asset", "employee_id", string="Tài sản và Công cụ"
    )
    children_ids = fields.One2many(
        "employee.children", "employee_id", string="Thông tin con"
    )
    count_children = fields.Integer("Số con", compute="compute_count_children")
    parent_id = fields.Many2one(
        "hr.employee",
        string="Quản lý trực tiếp",
        compute="compute_parent_id",
        store=True,
        readonly=False,
        tracking=True,
    )
    coach_id = fields.Many2one(
        "hr.employee",
        string="Quản lý cấp trên",
        compute="compute_coach_id",
        store=True,
        readonly=False,
        tracking=True,
    )
    salary_history_ids = fields.One2many(
        "contract.salary.history", "employee_id", "Lịch sử điều chỉnh lương"
    )
    mobile_phone = fields.Char(tracking=True)

    @api.depends("group_id", "group_id.manager_id")
    def compute_parent_id(self):
        for rec in self:
            if rec.group_id:
                rec.parent_id = rec.group_id.manager_id

    @api.depends("department_id", "department_id.manager_id")
    def compute_coach_id(self):
        for rec in self:
            if rec.department_id:
                rec.coach_id = rec.department_id.manager_id

    @api.onchange("work_status")
    def onchange_work_status(self):
        if self.work_status == "quited":
            self.parent_id = False
            self.coach_id = False

    def clear_parent_coach_id(self):
        employees = self.env["hr.employee"].search([("work_status", "=", "quited")])
        for emp in employees:
            emp.parent_id = False
            emp.coach_id = False

    @api.depends("children_ids")
    def compute_count_children(self):
        for rec in self:
            rec.count_children = len(rec.children_ids)

    @api.depends("child_family_ids")
    def compute_count_child(self):
        for rec in self:
            rec.count_child = len(rec.child_family_ids.ids)

    @api.constrains("identification_id")
    def check_constrains_identification_id(self):
        pattern = r"^\d{12}$"
        for rec in self:
            if rec.identification_id:
                employees = self.env["hr.employee"].search(
                    [
                        ("id", "!=", rec.id),
                        ("identification_id", "=", rec.identification_id),
                    ],
                    limit=1,
                )
                if len(employees) > 0:
                    raise ValidationError(f"CCCD bị trùng với {employees.name}.")
                if not re.match(pattern, rec.identification_id):
                    raise ValidationError("CCCD không hợp lệ! Phải gồm đúng 12 chữ số.")

    @api.constrains("tax_employee")
    def check_constrains_tax_employee(self):
        pattern = r"^\d{12}$"
        for rec in self:
            if rec.tax_employee:
                employees = self.env["hr.employee"].search(
                    [("id", "!=", rec.id), ("tax_employee", "=", rec.tax_employee)],
                    limit=1,
                )
                if len(employees) > 0:
                    raise ValidationError(f"MST bị trùng với {employees.name}.")
                if not re.match(pattern, rec.tax_employee):
                    raise ValidationError("MST không hợp lệ! Phải gồm đúng 12 chữ số.")

    @api.constrains("insurance_code")
    def check_constrains_insurance_code(self):
        pattern = r"^\d{10}$"
        for rec in self:
            if rec.insurance_code:
                employees = self.env["hr.employee"].search(
                    [("id", "!=", rec.id), ("insurance_code", "=", rec.insurance_code)],
                    limit=1,
                )
                if len(employees) > 0:
                    raise ValidationError(f"Số sổ BHXH bị trùng với {employees.name}.")
                if not re.match(pattern, rec.insurance_code):
                    raise ValidationError(
                        "Số sổ BHXH không hợp lệ! Phải gồm đúng 10 chữ số."
                    )

    @api.constrains("work_email")
    def check_constrains_work_email(self):
        for rec in self:
            if rec.work_email:
                employees = self.env["hr.employee"].search(
                    [("id", "!=", rec.id), ("work_email", "=", rec.work_email)], limit=1
                )
                if len(employees) > 0:
                    raise ValidationError(
                        f"Email công ty bị trùng với {employees.name}."
                    )

    @api.constrains("mobile_phone", "private_phone")
    def check_constrains_mobile_phone(self):
        pattern = r"^(0\d{9}|84\d{9}|\+84\d{9})$"
        for rec in self:
            if rec.mobile_phone:
                employees = self.env["hr.employee"].search(
                    [("id", "!=", rec.id), ("mobile_phone", "=", rec.mobile_phone)],
                    limit=1,
                )
                if len(employees) > 0:
                    raise ValidationError(f"SĐT bị trùng với {employees.name}.")
                if not re.match(pattern, rec.mobile_phone):
                    raise ValidationError(
                        "SĐT không hợp lệ! Phải bắt đầu bằng 0 hoặc 84 hoặc +84 và có 9 chữ số tiếp theo."
                    )

            if rec.private_phone:
                employees = self.env["hr.employee"].search(
                    [("id", "!=", rec.id), ("private_phone", "=", rec.private_phone)],
                    limit=1,
                )
                if len(employees) > 0:
                    raise ValidationError(f"SĐT bị trùng với {employees.name}.")
                if not re.match(pattern, rec.private_phone):
                    raise ValidationError(
                        "SĐT không hợp lệ! Phải bắt đầu bằng 0 hoặc 84 hoặc +84 và có 9 chữ số tiếp theo."
                    )

    # --- Mã chức danh ---
    DIRECTOR_CODES = ("GDKV_I", "GDKV_II", "GDKV_III", "GDKV_IV", "GDKV_V", "GDKV_VI")
    MANAGER_CODES = ("QLCN",)
    ASSISTANT_CODES = ("CD_151",)
    SALE_CODES = ("CV60",)
    CASHIER_CODES = ("CV61",)
    RECEPTION_CODES = ("NV42",)

    # --- Map chức danh → field định biên tương ứng ---
    BUSINESS_ROLE_MAP = {
        "DIRECTOR_CODES": "approve_director",
        "MANAGER_CODES": "approve_manager",
        "ASSISTANT_CODES": "approve_assistant",
        "SALE_CODES": "approve_sale",
        "CASHIER_CODES": "approve_cashier",
        "RECEPTION_CODES": "approve_receptionist",
    }

    # --- Map khu vực cho giám đốc khu vực ---
    AREA_CODE_MAP = {
        "GDKV_I": "KV1",
        "GDKV_II": "KV2",
        "GDKV_III": "KV3",
        "GDKV_IV": "KV4",
        "GDKV_V": "KV5",
        "GDKV_VI": "KV6",
    }

    def check_headcount(self):
        StaffingPlan = self.env["staffing.plan"]
        today = date.today()
        for emp in self:
            area = emp.area_category_id
            job = emp.job_id
            dept = emp.department_id

            if not area:
                continue

            if area.code != "KKD":
                planned = job.planned_headcount or 0
                current_count = self.search_count(
                    [
                        ("id", "!=", emp.id),
                        ("job_id", "=", job.id),
                        ("work_status", "=", "working"),
                    ]
                )
                if emp.work_status == "working" and planned <= current_count:
                    raise ValidationError(
                        _(
                            "Số lượng nhân viên cho chức danh '%s' đã đạt định biên (%s người). Không thể thêm hoặc chuyển nhân viên vào chức danh này."
                        )
                        % (job.name, planned)
                    )
            else:
                staffing_plans = StaffingPlan.search(
                    [
                        ("type", "=", "business"),
                        ("state", "=", "approved"),
                        ("start_date", "<=", today),
                        ("end_date", ">=", today),
                    ]
                )
                if not staffing_plans:
                    continue

                plan_lines = self.env["staffing.plan.line"].search(
                    [
                        ("plan_id", "in", staffing_plans.ids),
                        ("department_id", "=", dept.id),
                    ]
                )
                if not plan_lines:
                    continue

                pos_code = job.position_code

                # --- Giám đốc khu vực ---
                if pos_code in self.DIRECTOR_CODES:
                    approve_field = "approve_director"
                    area_code = self.AREA_CODE_MAP.get(pos_code)
                    approved_headcount = sum(plan_lines.mapped(approve_field))
                    current_count = self.search_count(
                        [
                            ("id", "!=", emp.id),
                            ("work_status", "=", "working"),
                            ("job_id.position_code", "=", pos_code),
                            ("department_id.code", "=", area_code),
                        ]
                    )
                    if approved_headcount <= current_count:
                        raise ValidationError(
                            _(
                                "Định biên cho chức danh '%s' khu vực %s đã đạt tối đa %s người."
                            )
                            % (job.name, area_code or dept.name, approved_headcount)
                        )

                # --- Quản lý chi nhánh ---
                elif pos_code in self.MANAGER_CODES:
                    self._check_business_role(emp, plan_lines, "approve_manager")

                # --- Trợ lý chi nhánh ---
                elif pos_code in self.ASSISTANT_CODES:
                    self._check_business_role(emp, plan_lines, "approve_assistant")

                # --- Nhân viên bán hàng ---
                elif pos_code in self.SALE_CODES:
                    self._check_business_role(emp, plan_lines, "approve_sale")

                # --- Nhân viên thu ngân ---
                elif pos_code in self.CASHIER_CODES:
                    self._check_business_role(emp, plan_lines, "approve_cashier")

                # --- Nhân viên tiếp đón ---
                elif pos_code in self.RECEPTION_CODES:
                    self._check_business_role(emp, plan_lines, "approve_receptionist")

    def _check_business_role(self, emp, plan_lines, approve_field):
        if emp.work_status != "working":
            return
        job = emp.job_id
        dept = emp.department_id
        approved_headcount = sum(plan_lines.mapped(approve_field))
        if not approved_headcount:
            return

        current_count = self.search_count(
            [
                ("id", "!=", emp.id),
                ("work_status", "=", "working"),
                ("job_id.position_code", "=", job.position_code),
                ("department_id", "=", dept.id),
            ]
        )
        if current_count >= approved_headcount:
            raise ValidationError(
                _(
                    "Định biên cho chức danh '%s' tại phòng ban '%s' đã đạt tối đa %s người."
                )
                % (job.name, dept.name, approved_headcount)
            )

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.check_headcount()
        return records

    def _create_work_status_history(self, new_status):
        """Hàm phụ trách tạo bản ghi lịch sử tình trạng làm việc"""
        for employee in self:
            old_status = employee.work_status
            if old_status != new_status:
                self.env["work.status.history"].sudo().create(
                    {
                        "employee_id": employee.id,
                        "old_work_status": old_status,
                        "new_work_status": new_status,
                        "effective_date": fields.Date.today(),
                    }
                )

    def write(self, vals):
        if "onboard_time" in vals:
            history_vals_list = []
            for employee in self:
                if employee.onboard_time and not employee.work_status_history_ids:
                    history_vals_list.append(
                        {
                            "employee_id": employee.id,
                            "new_work_status": "working",
                            "start_date": employee.onboard_time,
                        }
                    )
            if history_vals_list:
                self.env["work.status.history"].create(history_vals_list)
        # if 'work_status' in vals:
        #     self._create_work_status_history(vals.get('work_status'))
        if vals.get("work_status") == "quited":
            for record in self:
                if record.user_id:
                    record.user_id.sudo().write({"active": False})
        res = super().write(vals)
        self.check_headcount()
        return res

    @api.depends("work_contact_id", "work_contact_id.phone", "work_contact_id.email")
    def _compute_work_contact_details(self):
        for employee in self:
            if employee.work_contact_id:
                # Chỉ cập nhật nếu số điện thoại hiện tại đang trống
                if not employee.mobile_phone:
                    employee.mobile_phone = employee.work_contact_id.phone
                # Tương tự cho email
                if not employee.work_email:
                    employee.work_email = employee.work_contact_id.email

    def action_deactivate_off_employee_users(self):
        off_employees = self.search(
            [
                ("work_status", "=", "quited"),
                ("user_id", "!=", False),
            ]
        )
        user_ids = off_employees.mapped("user_id")
        user_ids.sudo().write({"active": False})

    @api.model
    def get_employee_social_insurance(self):
        employee = self.sudo().search([("user_id", "=", self._uid)], limit=1)
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên.")
        data = {}
        field_insurance_status = self.fields_get(["insurance_status"])[
            "insurance_status"
        ]
        insurance_status_dict = dict(field_insurance_status["selection"])
        if employee.insurance_status == "paying":
            data = {
                "insurance_status": employee.insurance_status,
                "insurance_status_label": insurance_status_dict.get(
                    employee.insurance_status, ""
                ),
                "employee_name": employee.name if employee.name else "",
                "sv_social_insurance_id": employee.sv_social_insurance_id.id
                if employee.sv_social_insurance_id
                else 0,
                "sv_social_insurance_name": employee.sv_social_insurance_id.name
                if employee.sv_social_insurance_id
                else "",
                "insurance_code": employee.insurance_code
                if employee.insurance_code
                else "",
                "insurance_join_date": employee.insurance_join_date,
                "registered_hospital_id": employee.registered_hospital_id.id
                if employee.registered_hospital_id
                else 0,
                "registered_hospital_name": employee.registered_hospital_id.name
                if employee.registered_hospital_id
                else "",
            }
        return data

    @api.model
    def get_employee_health_insurance(self):
        employee = self.sudo().search([("user_id", "=", self._uid)], limit=1)
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên.")
        data = {}
        field_insurance_other_status = self.fields_get(["insurance_other_status"])[
            "insurance_other_status"
        ]
        insurance_other_status_dict = dict(field_insurance_other_status["selection"])
        field_insurance_other_object = self.fields_get(["insurance_other_object"])[
            "insurance_other_object"
        ]
        insurance_other_object_dict = dict(field_insurance_other_object["selection"])
        if employee.insurance_other_status == "join":
            list_relative = []
            for rel in employee.relative_ids:
                field_gender = rel.fields_get(["gender"])["gender"]
                gender_dict = dict(field_gender["selection"])
                field_relationship = rel.fields_get(["relationship"])["relationship"]
                relationship_dict = dict(field_relationship["selection"])
                field_object = rel.fields_get(["object"])["object"]
                object_dict = dict(field_object["selection"])
                list_relative.append(
                    {
                        "name": rel.name if rel.name else "",
                        "identify_number": rel.identify_number
                        if rel.identify_number
                        else "",
                        "birth_date": rel.birth_date if rel.birth_date else "",
                        "gender": rel.gender if rel.gender else "",
                        "gender_label": gender_dict.get(rel.gender, ""),
                        "relationship": rel.relationship if rel.relationship else "",
                        "relationship_label": relationship_dict.get(
                            rel.relationship, ""
                        ),
                        "package_int": rel.package_int if rel.package_int else 0,
                        "start_date": rel.start_date if rel.start_date else "",
                        "end_date": rel.end_date if rel.end_date else "",
                        "object": rel.object if rel.object else "",
                        "object_label": object_dict.get(rel.object, ""),
                        "phone": rel.phone if rel.phone else "",
                    }
                )
            data = {
                "insurance_other_status": employee.insurance_other_status,
                "insurance_other_status_label": insurance_other_status_dict.get(
                    employee.insurance_other_status, ""
                ),
                "employee_name": employee.name if employee.name else "",
                "insurance_other_name": employee.insurance_other_name
                if employee.insurance_other_name
                else "",
                "insurance_other_package_int": employee.insurance_other_package_int
                if employee.insurance_other_package_int
                else 0,
                "insurance_other_start": employee.insurance_other_start
                if employee.insurance_other_start
                else "",
                "insurance_other_end": employee.insurance_other_end
                if employee.insurance_other_end
                else "",
                "insurance_other_object": employee.insurance_other_object
                if employee.insurance_other_object
                else "",
                "insurance_other_object_label": insurance_other_object_dict.get(
                    employee.insurance_other_object, ""
                ),
                "relative_ids": list_relative,
            }
        return data

    @api.model
    def get_employee_taxes(self):
        employee = self.sudo().search([("user_id", "=", self._uid)], limit=1)
        if not employee.exists():
            raise UserError("Không tìm thấy nhân viên.")

        list_child = []
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url").rstrip("/")
        )
        for rec in employee.child_family_ids:
            file_list = []
            field_gender = rec.fields_get(["gender"])["gender"]
            gender_dict = dict(field_gender["selection"])
            field_relationship = rec.fields_get(["relationship"])["relationship"]
            relationship_dict = dict(field_relationship["selection"])
            attachments = rec.other_attachment_ids
            for att in attachments:
                att.write({"public": True})
                file_list.append(
                    {
                        "id": att.id,
                        "name": att.name,
                        "mimetype": att.mimetype,
                        "file_size": att.file_size,
                        "url": f"{base_url}/web/content/{att.id}",
                        "download_url": f"{base_url}/web/content/{att.id}?download=true",
                    }
                )

            list_child.append(
                {
                    "name": rec.name if rec.name else "",
                    "date": rec.date if rec.date else "",
                    "gender_dict": rec.gender if rec.gender else "",
                    "gender_label": gender_dict.get(rec.relationship, ""),
                    "tax_code": rec.tax_code if rec.tax_code else "",
                    "id_card": rec.id_card if rec.id_card else "",
                    "relationship": rec.relationship if rec.relationship else "",
                    "relationship_label": relationship_dict.get(rec.relationship, ""),
                    "number_birth_cer": rec.number_birth_cer
                    if rec.number_birth_cer
                    else "",
                    "book": rec.book if rec.book else "",
                    "city_place_of_birth": rec.city_place_of_birth.id
                    if rec.city_place_of_birth
                    else 0,
                    "city_place_of_birth_name": rec.city_place_of_birth.name
                    if rec.city_place_of_birth
                    else "",
                    "ward_place_of_birth": rec.ward_place_of_birth.id
                    if rec.ward_place_of_birth
                    else 0,
                    "ward_place_of_birth_name": rec.ward_place_of_birth.name
                    if rec.ward_place_of_birth
                    else "",
                    "start_date": rec.start_date if rec.start_date else "",
                    "end_date": rec.end_date if rec.end_date else "",
                    "file_list": file_list,
                }
            )
        return {
            "tax_employee": employee.tax_employee if employee.tax_employee else "",
            "employee_name": employee.name if employee.name else "",
            "count_child": employee.count_child if employee.count_child else 0,
            "list_child": list_child,
        }

    @api.model
    def get_all_pending_approvals_mobile(self):
        """
        API Mobile: Lấy số lượng và danh sách phiếu cần duyệt.
        Quét qua các bản ghi chờ duyệt và lấy duy nhất 1 bước duyệt hiện tại.
        """
        user_id = self.env.user.id
        target_configs = {
            "gtc": {"model": "hr.attendance.explanation", "label": "Giải trình công"},
            "leave": {"model": "hr.leave", "label": "Đăng ký nghỉ phép"},
            "overtime": {"model": "hr.leave", "label": "Đăng ký OT"},
            "resignation": {"model": "resignation.letter", "label": "Nghỉ việc"},
        }
        counts = dict.fromkeys(target_configs.keys(), 0)
        details = {k: [] for k in target_configs}
        for key, config in target_configs.items():
            model_name = config["model"]
            Model = self.env[model_name].sudo()
            # 1. Lấy trạng thái chờ duyệt từ ir.model
            ir_model = (
                self.env["ir.model"]
                .sudo()
                .search([("model", "=", model_name)], limit=1)
            )
            if not ir_model or not ir_model.state_approval:
                continue
            field_state = Model.fields_get(["state"])["state"]
            state_selection_dict = dict(field_state.get("selection", []))
            # 2. Tìm tất cả records thuộc trạng thái chờ duyệt (ví dụ: 'waiting', 'validate1')
            records = (
                self.env[model_name]
                .sudo()
                .search([("state", "=", ir_model.state_approval)])
            )
            for rec in records:
                # Phân loại cho hr.leave
                if model_name == "hr.leave":
                    if key == "leave" and rec.type not in ("leave", False):
                        continue
                    if key == "overtime" and rec.type != "overtime":
                        continue
                # 3. Lấy DUY NHẤT 1 bước duyệt hiện tại để tránh lỗi dữ liệu rác
                current_progress = rec.x_approval_progress_ids.filtered(
                    lambda p: p.progress_check
                )
                if not current_progress:
                    continue
                # Chỉ lấy bản ghi đầu tiên nếu có nhiều line bị lỗi progress_check
                progress = current_progress[0]
                template = progress.approval_template_id
                current_step_id = progress.step_approval_id.id
                # 4. Kiểm tra User hiện tại có trong danh sách người duyệt của bước này không
                if template and template.stages:
                    target_stage = template.stages.filtered(
                        lambda s, curr_id=current_step_id: s.stage_id.id == curr_id
                    )
                    # Kiểm tra user_id nằm trong computed field 'users' của stage
                    if target_stage and user_id in target_stage[0].users.ids:
                        counts[key] += 1
                        stage_config = target_stage[0]
                        details[key].append(
                            {
                                "id": rec.id,
                                "name": rec.name or rec.display_name or "",
                                "employee_id": rec.employee_id.id
                                if hasattr(rec, "employee_id")
                                else 0,
                                "employee_name": rec.employee_id.name
                                if hasattr(rec, "employee_id")
                                else "",
                                "employee_code": rec.employee_id.employee_code
                                if hasattr(rec, "employee_id")
                                else "",
                                "state": rec.state,
                                "label_state": state_selection_dict.get(
                                    rec.state, rec.state
                                ),
                                "stage_name": stage_config.stage_id.name,
                                "description": config["label"],
                            }
                        )
        counts["total_all"] = sum(counts.values())
        return {"summary": counts, "details": details}

    def _get_pending_count_for_user(self, user_id):
        """
        Hàm dùng chung để đếm số phiếu chờ duyệt của một User cụ thể.
        """
        target_models = ["hr.attendance.explanation", "hr.leave", "resignation.letter"]
        total_all = 0
        for model_name in target_models:
            if model_name not in self.env:
                continue
            Model = self.env[model_name].sudo()
            ir_model = (
                self.env["ir.model"]
                .sudo()
                .search([("model", "=", model_name)], limit=1)
            )
            if not ir_model or not ir_model.state_approval:
                continue
            # Tìm các bản ghi đang ở trạng thái chờ duyệt của model đó
            records = Model.search([("state", "=", ir_model.state_approval)])
            for rec in records:
                # Tìm bước duyệt đang active (progress_check = True)
                current_progress = rec.x_approval_progress_ids.filtered(
                    lambda p: p.progress_check
                )
                if not current_progress:
                    continue
                progress = current_progress[0]
                template = progress.approval_template_id
                current_step_id = progress.step_approval_id.id
                if template and template.stages:
                    # Kiểm tra xem user_id truyền vào có nằm trong stage hiện tại không
                    target_stage = template.stages.filtered(
                        lambda s, c_id=current_step_id: s.stage_id.id == c_id
                    )
                    if target_stage and user_id in target_stage[0].users.ids:
                        total_all += 1
        return total_all

    @api.model
    def get_pending_approvals_count_only(self):
        """
        API Mobile rút gọn: Chỉ trả về tổng số lượng phiếu cần duyệt (total_all).
        Tối ưu hiệu năng bằng cách bỏ qua việc lấy thông tin chi tiết và nhãn trạng thái.
        """
        return {"total_all": self._get_pending_count_for_user(self.env.user.id)}

    @api.model
    def cron_push_global_notification(self):
        fastapi_param = self.env["ir.config_parameter"].sudo().get_param("fastapi.notification.url")
        if not fastapi_param:
            return
        else:
            fastapi_url = fastapi_param.rstrip("/")
        api_url = f"{fastapi_url}/api/send-noti"
        # api_url = f"http://localhost:8080/api/send-noti"
        employees = self.search([("fcm_token", "!=", False)])
        for emp in employees:
            count = self._get_pending_count_for_user(emp.user_id.id)
            token = emp.fcm_token
            if count > 0:
                payload = {
                    "message": {
                        "token": token,
                        "notification": {
                            "title": "Thông báo",  # Thông báo
                            "body": f"Bạn có {count} phiếu cần duyệt.",
                        },
                        "android": {
                            "ttl": "3600s",
                            "notification": {"notification_count": count},
                        },
                        "apns": {"badge": count},
                    }
                }
                try:
                    # headers = {'Content-Type': 'application/json'}
                    response = requests.post(api_url, json=payload, timeout=10)
                    if response.status_code == 200:
                        _logger.info(f"Đã gửi thông báo thành công cho {emp.name}")
                    else:
                        _logger.warning(f"Lỗi FastAPI ({emp.name}): {response.text}")
                except Exception as e:
                    _logger.error(f"Không thể kết nối FastAPI tại {api_url}: {str(e)}")
                except Exception as e:
                    _logger.error(f"Lỗi khi gọi API tại {api_url}: {str(e)}")
