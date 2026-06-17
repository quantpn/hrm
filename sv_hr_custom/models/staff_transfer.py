from odoo import api, fields, models, _
from docxtpl import DocxTemplate
import base64
import io
import os
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, date
import pytz
import html
from dateutil.relativedelta import relativedelta


class StaffTransfer(models.Model):
    _name = "staff.transfer"
    _description = "Điều chuyển, miễn nhiệm, bãi nhiệm, bổ nhiệm nhân sự"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "effective_date desc, id desc"

    type = fields.Selection(
        [
            ("appoint", "Bổ nhiệm"),
            ("concurrent", "Kiêm nhiệm"),
            ("adjust_salary", "ĐC lương"),
            ("assignment", "Phân công CV"),
            ("adjust", "Điều chuyển"),
            ("released", "Miễn nhiệm"),
        ],
        string="Loại",
        required=True,
    )
    employee_id = fields.Many2one(
        "hr.employee", "Nhân viên", required=True, ondelete="restrict"
    )
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên", store=True
    )
    onboard_time = fields.Date("Ngày vào làm", related="employee_id.onboard_time")
    content = fields.Char("Nội dung (Lý do)")
    effective_date = fields.Date(
        "Ngày có hiệu lực", default=fields.Date.today, required=True, tracking=True
    )
    expiration_date = fields.Date("Ngày hết hiệu lực", tracking=True)
    is_challenge = fields.Boolean("Có thử thách", default=False)
    ceo_approved = fields.Boolean("Tờ trình đã được duyệt", default=False)
    current_department_id = fields.Many2one(
        "hr.department",
        "Phòng ban/ Khu vực",
        compute="compute_current_department_id",
        store=True,
    )
    current_company_id = fields.Many2one(
        "res.company", "Công ty", related="current_department_id.company_id"
    )
    current_division = fields.Many2one(
        "sv.division", "Khối", compute="compute_current_division", store=True
    )
    current_group_id = fields.Many2one(
        "sv.employee.group",
        string="Nhóm/ Chi nhánh hiện tại",
        compute="compute_current_group_id",
        store=True,
    )
    cur_position_id = fields.Many2one(
        "hr.job", "Chức danh", compute="compute_cur_position_id", store=True
    )
    cur_job_title_id = fields.Many2one(
        "hr.job.title", string="Chức vụ", compute="compute_cur_job_title_id", store=True
    )
    cur_level_id = fields.Many2one(
        "sv.level.job",
        string="Cấp bậc hiện tại",
        related="cur_job_title_id.level_id",
        store=True,
    )
    current_parent_id = fields.Many2one(
        "hr.employee",
        "Quản lý trực tiếp",
        compute="compute_current_parent_id",
        store=True,
    )
    current_coach_id = fields.Many2one(
        "hr.employee",
        "Quản lý cấp trên",
        compute="compute_current_coach_id",
        store=True,
    )
    currency_id = fields.Many2one(
        "res.currency", "Tiền tệ", default=lambda self: self.env.company.currency_id
    )
    current_salary = fields.Monetary(
        "Thu nhập hiện tại", compute="compute_current_salary", store=True
    )
    cur_area_category_id = fields.Many2one(
        "area.category",
        string="Khu vực hiện tại",
        compute="compute_cur_area_category_id",
        store=True,
    )
    area_category_id = fields.Many2one("area.category", string="Khu vực")
    department_id = fields.Many2one(
        "hr.department", "Phòng ban/ Khu vực", ondelete="restrict"
    )
    company_id = fields.Many2one(
        "res.company", "Công ty", related="department_id.company_id"
    )
    division = fields.Many2one(
        "sv.division",
        "Khối",
        related="department_id.division_id",
    )
    group_id = fields.Many2one(
        "sv.employee.group", string="Nhóm/ Chi nhánh", ondelete="restrict"
    )

    job_id = fields.Many2one("hr.job", "Chức danh", ondelete="restrict")
    job_title_id = fields.Many2one(
        "hr.job.title", string="Chức vụ", ondelete="restrict"
    )
    level_id = fields.Many2one(
        "sv.level.job", string="Cấp bậc", related="job_title_id.level_id", store=True
    )
    position_ids = fields.Many2many(
        "hr.job",
        "transfer_position_hr_job_rel",
        "transfer_id",
        "job_id",
        "Chức danh kiêm nhiệm",
    )
    parent_id = fields.Many2one("hr.employee", "Quản lý trực tiếp", ondelete="restrict")
    coach_id = fields.Many2one("hr.employee", "Quản lý cấp trên", ondelete="restrict")
    salary = fields.Monetary("Thu nhập đề xuất")
    suggested_allowance = fields.Monetary("Phụ cấp đề xuất")
    start_date = fields.Date("Ngày bắt đầu")
    end_date = fields.Date("Ngày kết thúc")
    hr_note = fields.Text("Ý kiến của phòng HCNS")
    note = fields.Text("Đề xuất")
    comment = fields.Char("Góp ý")
    state = fields.Selection(
        [
            ("draft", "Dự thảo"),
            ("waiting", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("refused", "Từ chối"),
            ("cancel", "Hủy"),
        ],
        default="draft",
        string="Trạng thái",
        required=True,
        copy=False,
        tracking=True,
    )
    name = fields.Char("Mã tờ trình", copy=False, readonly=True, default="New")
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "transfer_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_st_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    work_assignment = fields.Char("Phân công công việc")
    released_position = fields.Boolean(
        "Miễn nhiệm chức danh kiêm nhiệm",
        help='Chỉ áp dụng khi loại là "Miễn nhiệm"',
    )
    possible_job_ids = fields.Many2many(
        "hr.job", compute="_compute_possible_job_ids", string="Chức danh có thể chọn"
    )
    allowed_group_ids = fields.Many2many(
        "sv.employee.group", compute="_compute_allowed_group_ids", string="Nhóm hợp lệ"
    )
    wage = fields.Monetary(
        "Lương cơ bản",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    shift_meal_allowance = fields.Monetary(
        "Hỗ trợ ăn ca",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    fuel_allowance = fields.Monetary(
        "Hỗ trợ xăng xe",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    phone_allowance = fields.Monetary(
        "Hỗ trợ điện thoại",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    travel_allowance = fields.Monetary(
        "Hỗ trợ đi lại",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    performance_bonus = fields.Monetary(
        "Thưởng hiệu quả công việc",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    performance_salary = fields.Monetary(
        "Lương hiệu suất",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )

    computer_allowance = fields.Monetary(
        "Phụ cấp máy tính",
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
        tracking=True,
    )
    tools_allowance = fields.Monetary(
        "Phụ cấp CCDC khác",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    concurrent_allowance = fields.Monetary(
        "Phụ cấp kiêm nhiệm",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    new_concurrent_allowance = fields.Monetary(
        "Phụ cấp kiêm nhiệm",
        tracking=True,
        help="Phụ cấp kiêm nhiệm đề xuất ở tờ trình kiêm nhiệm",
    )
    overtime_allowance = fields.Monetary(
        "Phụ cấp tăng ca",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    night_shift_allowance = fields.Monetary(
        "Phụ cấp ca đêm",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    accommodation_allowance = fields.Monetary(
        "Phụ cấp lưu trú",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    cashier_allowance = fields.Monetary(
        "Phụ cấp thu ngân",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    road_allowance = fields.Monetary(
        "Phụ cấp cung đường",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    special_allowance = fields.Monetary(
        "Phụ cấp đặc thù",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    other_one_allowance = fields.Monetary(
        "Phụ cấp khác 1",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    other_two_allowance = fields.Monetary(
        "Phụ cấp khác 2",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    other_three_allowance = fields.Monetary(
        "Phụ cấp khác 3",
        tracking=True,
        compute="_compute_salary_components",
        inverse="_inverse_salary_components",
        store=True,
        readonly=False,
    )
    contract_id = fields.Many2one(
        "hr.version", "Hợp đồng", compute="compute_version", store=True
    )
    negotiable_income = fields.Monetary(
        "Thu nhập thỏa thuận",
        tracking=True,
        compute="compute_negotiable_income",
        store=True,
    )
    total_salary = fields.Monetary(
        "Tổng thu nhập", compute="compute_total_salary", store=True
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )
    attachment_ids = fields.Many2many("ir.attachment", string="File đính kèm")
    show_salary_info = fields.Boolean(compute="_compute_show_salary_info")

    def _compute_show_salary_info(self):
        user = self.env.user
        is_privileged = (
            user.has_group("base.group_system")
            or user.has_group("sv_security.sv_hr_manager")
            or user.has_group("sv_security.sv_director")
        )
        is_cb_manager = user.has_group("sv_security.sv_c_and_b_manager")
        for rec in self:
            if is_privileged:
                rec.show_salary_info = True
            elif is_cb_manager:
                area = rec.employee_id.area_category_id
                if area and user.id in area.cb_manager_user_ids.ids:
                    rec.show_salary_info = True
                else:
                    rec.show_salary_info = False
            else:
                rec.show_salary_info = False

    def export_data(self, fields_to_export):
        """
        Ghi đè hàm xuất dữ liệu để chặn các trường lương nếu show_salary_info = False
        """
        salary_fields = [
            "wage",
            "performance_salary",
            "shift_meal_allowance",
            "fuel_allowance",
            "phone_allowance",
            "travel_allowance",
            "performance_bonus",
            "negotiable_income",
            "computer_allowance",
            "total_salary",
            "tools_allowance",
            "concurrent_allowance",
            "special_allowance",
            "cashier_allowance",
            "overtime_allowance",
            "accommodation_allowance",
            "road_allowance",
            "night_shift_allowance",
            "other_one_allowance",
            "other_two_allowance",
            "other_three_allowance",
            "current_salary",
            "salary",
            "suggested_allowance",
        ]
        # 2. Kiểm tra xem trong danh sách người dùng chọn xuất có trường lương không
        has_salary_field = any(
            any(sf in f for sf in salary_fields) for f in fields_to_export
        )
        if has_salary_field:
            for record in self:
                if not record.show_salary_info:
                    raise UserError(
                        _(
                            "Bạn không có quyền xuất thông tin lương của nhân viên: %s do không thuộc khu vực quản lý hoặc không có quyền ưu tiên."
                        )
                        % record.employee_id.name
                    )

        return super().export_data(fields_to_export)

    def action_create_salary_adjustment(self):
        self.ensure_one()
        view_id = self.env.ref("sv_hr_custom.view_staff_transfer_form_adjust_salary").id
        return {
            "name": "Điều chỉnh lương",
            "type": "ir.actions.act_window",
            "res_model": "staff.transfer",
            "view_mode": "form",
            "view_id": view_id,
            "views": [(view_id, "form")],
            "target": "current",
            "context": {
                "default_type": "adjust_salary",
                "default_employee_id": self.employee_id.id,
            },
        }

    @api.onchange("ceo_approved")
    def onchange_ceo_approved(self):
        if self.ceo_approved:
            self.state = "approved"

    @api.constrains("type", "effective_date", "state", "employee_id")
    def _check_unique_transfer_date(self):
        for record in self:
            if record.state == "cancel":
                continue
            domain = [
                ("id", "!=", record.id),
                ("employee_id", "=", record.employee_id.id),
                ("type", "=", record.type),
                ("effective_date", "=", record.effective_date),
                ("state", "!=", "cancel"),
            ]
            duplicate = self.search(domain, limit=1)
            if duplicate:
                type_label = dict(self._fields["type"].selection).get(record.type)
                raise ValidationError(
                    _(
                        "Nhân viên [%s] đã có một tờ trình '%s' trong ngày %s. Vui lòng kiểm tra lại để tránh tạo trùng!"
                    )
                    % (
                        record.employee_id.display_name,
                        type_label,
                        record.effective_date.strftime("%d/%m/%Y"),
                    )
                )

    def _inverse_salary_components(self):
        # Hàm inverse để trống giúp Odoo hiểu rằng giá trị
        # người dùng nhập tay sẽ được lưu trực tiếp vào Database (store=True)
        pass

    @api.depends("contract_id", "type", "employee_id", "effective_date")
    def _compute_salary_components(self):
        SALARY_FIELDS = [
            "wage",
            "performance_salary",
            "shift_meal_allowance",
            "fuel_allowance",
            "phone_allowance",
            "travel_allowance",
            "performance_bonus",
            "computer_allowance",
            "tools_allowance",
            "concurrent_allowance",
            "overtime_allowance",
            "night_shift_allowance",
            "accommodation_allowance",
            "cashier_allowance",
            "road_allowance",
            "special_allowance",
            "other_one_allowance",
            "other_two_allowance",
            "other_three_allowance",
        ]
        for rec in self:
            if rec.type == "adjust_salary" and rec.contract_id:
                # 1. Tìm tờ trình đã duyệt gần nhất trước ngày hiệu lực của bản ghi hiện tại
                prev_transfer = (
                    self.env["staff.transfer"]
                    .sudo()
                    .search(
                        [
                            ("contract_id", "=", rec.contract_id.id),
                            ("type", "=", "adjust_salary"),
                            ("state", "=", "approved"),
                            ("effective_date", "<", rec.effective_date),
                            ("id", "!=", rec._origin.id if rec._origin else rec.id),
                        ],
                        order="effective_date desc, id desc",
                        limit=1,
                    )
                )
                source = prev_transfer if prev_transfer else rec.contract_id
                for field in SALARY_FIELDS:
                    rec[field] = getattr(source, field, 0.0)
            elif rec.type == "concurrent":
                # 1. Tìm tờ trình dc luong đã duyệt gần nhất trước ngày hiệu lực của bản ghi hiện tại
                prev_transfer = (
                    self.env["staff.transfer"]
                    .sudo()
                    .search(
                        [
                            ("contract_id", "=", rec.contract_id.id),
                            ("type", "=", "adjust_salary"),
                            ("state", "=", "approved"),
                            ("effective_date", "<", rec.effective_date),
                        ],
                        order="effective_date desc, id desc",
                        limit=1,
                    )
                )
                if prev_transfer:
                    rec.concurrent_allowance = prev_transfer.concurrent_allowance
                else:
                    if rec.contract_id:
                        rec.concurrent_allowance = rec.contract_id.concurrent_allowance
            else:
                for field in SALARY_FIELDS:
                    rec[field] = rec[field] or 0.0

    @api.depends(
        "wage",
        "performance_salary",
        "shift_meal_allowance",
        "fuel_allowance",
        "phone_allowance",
        "travel_allowance",
        "performance_bonus",
    )
    def compute_negotiable_income(self):
        for rec in self:
            rec.negotiable_income = (
                rec.wage
                + rec.performance_salary
                + rec.shift_meal_allowance
                + rec.fuel_allowance
                + rec.phone_allowance
                + rec.travel_allowance
                + rec.performance_bonus
            )

    @api.depends(
        "negotiable_income",
        "computer_allowance",
        "tools_allowance",
        "concurrent_allowance",
        "special_allowance",
        "cashier_allowance",
        "overtime_allowance",
        "accommodation_allowance",
        "road_allowance",
        "night_shift_allowance",
        "other_one_allowance",
        "other_two_allowance",
        "other_three_allowance",
    )
    def compute_total_salary(self):
        for rec in self:
            rec.total_salary = (
                rec.negotiable_income
                + rec.computer_allowance
                + rec.tools_allowance
                + rec.concurrent_allowance
                + rec.special_allowance
                + rec.cashier_allowance
                + rec.overtime_allowance
                + rec.accommodation_allowance
                + rec.road_allowance
                + rec.night_shift_allowance
                + rec.other_one_allowance
                + rec.other_two_allowance
                + rec.other_three_allowance
            )

    @api.depends("employee_id")
    def compute_version(self):
        for rec in self:
            if (
                rec.type in ("adjust_salary", "concurrent", "adjust")
                and rec.employee_id
                and rec.effective_date
            ):
                version = self.env["hr.version"].search(
                    [
                        ("employee_id", "=", rec.employee_id.id),
                        ("contract_date_start", "<=", rec.effective_date),
                        "|",
                        ("contract_date_end", ">=", rec.effective_date),
                        ("contract_date_end", "=", False),
                    ],
                    limit=1,
                    order="contract_date_start desc",
                )
                rec.contract_id = version.id if version else False

    @api.depends("department_id")
    def _compute_allowed_group_ids(self):
        for rec in self:
            if rec.department_id:
                rec.allowed_group_ids = self.env["sv.employee.group"].search(
                    [("department_id", "=", rec.department_id.id)]
                )
            else:
                rec.allowed_group_ids = self.env["sv.employee.group"].search([])

    @api.onchange("released_position")
    def onchange_released_position(self):
        if self.released_position:
            self.job_id = False

    @api.depends(
        "employee_id", "released_position", "type", "department_id", "area_category_id"
    )
    def _compute_possible_job_ids(self):
        for rec in self:
            jobs = self.env["hr.job"]
            if rec.employee_id:
                if rec.type == "released":
                    jobs = (
                        rec.employee_id.position_ids
                        if rec.released_position
                        else self.env["hr.job"].search([])
                    )
                else:
                    # xét các tờ trình khác, nvkd thì chọn được tất cả chức danh, nhân viên khác thì chỉ chọn được chức danh của phòng ban hiện tại
                    is_business_employee = (
                        rec.area_category_id.code == "KKD"
                        if rec.area_category_id
                        else False
                    )
                    if rec.type == "adjust_salary":
                        is_business_employee = (
                            rec.employee_id.area_category_id.code == "KKD"
                            if rec.employee_id.area_category_id
                            else False
                        )
                    jobs = (
                        self.env["hr.job"].search([])
                        if is_business_employee
                        else self.env["hr.job"].search(
                            [("department_id", "=", rec.department_id.id)]
                        )
                    )
            rec.possible_job_ids = jobs

    def create_challenge(self):
        self.ensure_one()
        if self.area_category_id and self.area_category_id.code == "KKD":
            return {
                "name": "Tạo đánh giá",
                "type": "ir.actions.act_window",
                "res_model": "challenge.management",
                "view_mode": "form",
                "target": "current",
                "context": {
                    "default_employee_id": self.employee_id.id,
                    "default_start_date": self.start_date,
                    "default_end_date": self.end_date,
                },
            }
        return {
            "name": "Tạo đánh giá",
            "type": "ir.actions.act_window",
            "res_model": "challenge.employee",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_employee_id": self.employee_id.id,
                "default_start_date": self.start_date,
                "default_end_date": self.end_date,
            },
        }

    @api.onchange("department_id")
    def _onchange_department_id(self):
        if self.department_id:
            self.group_id = False

    @api.model_create_multi
    def create(self, vals_list):
        sequence_code = "staff.transfer.sequence"
        current_year = datetime.now().year
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                next_seq = self.env["ir.sequence"].next_by_code(sequence_code)
                vals["name"] = next_seq or f"TTHCNS/{current_year}/0000"
        return super().create(vals_list)

    @api.depends("employee_id")
    def compute_current_department_id(self):
        for rec in self:
            rec.current_department_id = rec.employee_id.department_id

    @api.depends("employee_id")
    def compute_cur_position_id(self):
        for rec in self:
            rec.cur_position_id = rec.employee_id.job_id if rec.employee_id else False

    @api.depends("current_department_id")
    def compute_current_division(self):
        for rec in self:
            rec.current_division = (
                rec.current_department_id.division_id
                if rec.current_department_id
                else False
            )

    @api.depends("employee_id")
    def compute_current_group_id(self):
        for rec in self:
            rec.current_group_id = (
                rec.employee_id.group_id if rec.employee_id else False
            )

    @api.depends("employee_id")
    def compute_cur_job_title_id(self):
        for rec in self:
            rec.cur_job_title_id = rec.employee_id.job_title_id

    @api.depends("employee_id")
    def compute_current_parent_id(self):
        for rec in self:
            rec.current_parent_id = rec.employee_id.parent_id

    @api.depends("employee_id")
    def compute_cur_area_category_id(self):
        for rec in self:
            rec.cur_area_category_id = rec.employee_id.area_category_id

    @api.depends("employee_id")
    def compute_current_coach_id(self):
        for rec in self:
            rec.current_coach_id = rec.employee_id.coach_id

    @api.depends("employee_id", "effective_date")
    def compute_current_salary(self):
        for rec in self:
            current_salary = 0.0
            if not rec.employee_id or not rec.effective_date:
                rec.current_salary = 0.0
                continue
            contract = self.env["hr.version"].search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("contract_date_start", "<=", rec.effective_date),
                    "|",
                    ("contract_date_end", ">=", rec.effective_date),
                    ("contract_date_end", "=", False),
                ],
                limit=1,
                order="contract_date_start desc",
            )
            if contract:
                r_id = rec._origin.id if rec._origin else rec.id
                r_eff_date = rec.effective_date
                prev_transfers = contract.adjust_salary_transfer_ids.filtered(
                    lambda t, current_id=r_id, current_date=r_eff_date: (
                        t.state == "approved"
                        and t.effective_date < current_date
                        and t.id != current_id
                    )
                ).sorted(key=lambda t: (t.effective_date, t.id), reverse=True)
                source = prev_transfers[0] if prev_transfers else contract
                current_salary = getattr(source, "negotiable_income", 0.0)
            rec.current_salary = current_salary

    def contract_salary_history(self, data=None):
        values = data
        self.env["contract.salary.history"].create(values)

    def set_approved(self):
        self.ensure_one()
        employee = self.employee_id
        if self.type in ("appoint", "adjust"):
            self.employee_id.department_id = self.department_id
            self.employee_id.job_id = self.job_id
            self.employee_id.group_id = self.group_id
            self.employee_id.parent_id = self.parent_id
            self.employee_id.job_title_id = self.job_title_id
            self.employee_id.coach_id = self.coach_id
            self.employee_id.area_category_id = self.area_category_id
        if self.type == "concurrent":
            if self.position_ids:
                to_add = [
                    jid
                    for jid in self.position_ids.ids
                    if jid not in employee.position_ids.ids
                ]
                if to_add:
                    employee.write({"position_ids": [(4, jid) for jid in to_add]})
        elif self.type == "released":
            if (
                self.job_id
                and self.job_id.id in employee.position_ids.ids
                and self.released_position
            ):
                employee.position_ids = [(3, self.job_id.id)]
            if not self.released_position:
                self.employee_id.department_id = self.department_id
                self.employee_id.job_id = self.job_id
                self.employee_id.group_id = self.group_id
                self.employee_id.parent_id = self.parent_id
                self.employee_id.job_title_id = self.job_title_id
                self.employee_id.coach_id = self.coach_id
        elif self.type == "assignment":
            self.employee_id.work_assignment = self.work_assignment
            self.employee_id.work_assignment_date = self.effective_date

        values = {
            "transfer_id": self.id,
            "name": self.name,
            "employee_id": self.employee_id.id,
            "job_id": self.job_id.id,
            "area_category_id": self.area_category_id.id,
            "division_id": self.division.id,
            "department_id": self.department_id.id,
            "group_id": self.group_id.id,
            "level_id": self.level_id.id,
            "expiration_date": self.expiration_date,
            "work_assignment": self.work_assignment,
            "cur_position_id": self.cur_position_id.id
            if self.cur_position_id
            else False,
            "proposer_date": self.create_date,
            "proposer_id": self.env.user.employee_id.id,
            "type": self.type,
            "content": self.content,
            "effective_date": self.effective_date,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "position_ids": [(6, 0, self.position_ids.ids)],
        }
        if self.type != "adjust_salary":
            self.env["working.process"].create(values)
        if self.type == "adjust_salary" and self.contract_id:
            data = {
                "wage": self.wage,
                "shift_meal_allowance": self.shift_meal_allowance,
                "fuel_allowance": self.fuel_allowance,
                "phone_allowance": self.phone_allowance,
                "travel_allowance": self.travel_allowance,
                "performance_bonus": self.performance_bonus,
                "performance_salary": self.performance_salary,
                "negotiable_income": self.negotiable_income,
                "computer_allowance": self.computer_allowance,
                "tools_allowance": self.tools_allowance,
                "concurrent_allowance": self.concurrent_allowance,
                "overtime_allowance": self.overtime_allowance,
                "night_shift_allowance": self.night_shift_allowance,
                "accommodation_allowance": self.accommodation_allowance,
                "cashier_allowance": self.cashier_allowance,
                "road_allowance": self.road_allowance,
                "special_allowance": self.special_allowance,
                "other_one_allowance": self.other_one_allowance,
                "other_two_allowance": self.other_two_allowance,
                "other_three_allowance": self.other_three_allowance,
                "total_salary": self.total_salary,
            }
            # self.contract_id.write(data)
            history_vals = dict(
                data,
                contract_id=self.contract_id.id,
                employee_id=self.employee_id.id,
                name=self.name,
                adjust_date=self.effective_date,
                transfer_id=self.id,
            )
            self.contract_salary_history(history_vals)

    def _cron_set_staff_transfer_approved(self):
        tz = pytz.timezone("Asia/Ho_Chi_Minh")
        today = datetime.now(tz).date()
        records = self.search(
            [("state", "=", "approved"), ("effective_date", "=", today)]
        )
        for rec in records:
            rec.set_approved()

    def refuse(self):
        self.write({"state": "refused"})

    def set_cancel(self):
        self.write({"state": "cancel"})

    def draft(self):
        self.write({"state": "draft"})

    def get_data_staff_transfer(self):
        if self.state != "approved":
            raise UserError("Bản ghi phải được duyệt mới có thể in!")
        today = datetime.today()
        current_title = self.cur_position_id.name if self.cur_position_id else ""
        current_division = (
            f"{self.current_division.name}" if self.current_division else ""
        )
        current_group_id = (
            f"{self.current_group_id.name}" if self.current_group_id else ""
        )
        current_department = f"{current_division}/{current_group_id}"
        title = ", ".join(self.position_ids.mapped("name"))

        division = f"{self.division.name}" if self.division else ""
        group_id = f"{self.group_id.name}" if self.group_id else ""
        department = f"{division}/{group_id}"

        return {
            "employee": self.employee_id.name or "",
            "employee_code": self.employee_id.employee_code or "",
            "job_position": self.employee_id.job_id.name
            if self.employee_id.job_id
            else "",
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "salary": f"{self.salary or 0.0:,.0f}".replace(",", "."),
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "current_title": current_title,
            "current_department": current_department,
            "title": title,
            "department": department,
            "work_assignment": self.work_assignment or "",
        }

    def action_open_adjust_salary(self):
        self.ensure_one()
        return {
            "name": "In quyết định",
            "type": "ir.actions.act_window",
            "res_model": "contract.adjust.salary",
            "view_mode": "form",
            "view_id": self.env.ref(
                "sv_hr_custom.view_contract_adjust_salary_wizard_form"
            ).id,
            "target": "new",
            "context": {
                "default_staff_transfer_id": self.id,
            },
        }

    def print_decision(self):
        self.ensure_one()
        if self.type == "appoint":
            attachment_id = self.action_print_appoint()
        elif self.type == "adjust":
            attachment_id = self.action_print_adjust()
        elif self.type == "concurrent":
            attachment_id = self.action_print_concurrent()
        # elif self.type == 'adjust_salary':
        #     attachment_id = self.action_print_adjust_salary()

        elif self.type == "assignment":
            attachment_id = self.action_print_assignment()
        elif self.type == "released":
            attachment_id = self.action_print_released()
        else:
            raise ValidationError("Không hỗ trợ loại quyết định này.")

        return {
            "type": "ir.actions.act_url",
            "url": f"/web/content/{attachment_id}?download=true",
            "target": "new",
        }

    def action_print_assignment(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "05_PCCV.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.cur_position_id.name if self.cur_position_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_group_str = (
            f"{self.current_group_id.name}" if self.current_group_id else ""
        )
        current_department_str = (
            f"{self.current_department_id.name}" if self.current_department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        department_str = f"{self.department_id.name}" if self.department_id else ""
        level = f"{level_str}"

        today = self.effective_date
        work_assignment = self.work_assignment if self.work_assignment else ""
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "work_assignment": work_assignment,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "group_str": group_str,
            "department_str": department_str,
            "current_group_str": current_group_str,
            "current_department_str": current_department_str,
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }
        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_PCCV_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_print_adjust(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "02_QD_dieu_chuyen.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.cur_position_id.name if self.cur_position_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_group_str = (
            f"{self.current_group_id.name}" if self.current_group_id else ""
        )
        current_department_str = (
            f"{self.current_department_id.name}" if self.current_department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        department_str = f"{self.department_id.name}" if self.department_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "group_str": group_str,
            "department_str": department_str,
            "current_group_str": current_group_str,
            "current_department_str": current_department_str,
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }
        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_dieu_chuyen_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_print_adjust_salary(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "04_QD_dc_luong.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.job_id.name if self.job_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_department_str = (
            f"{self.department_id.name}" if self.department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "current_department_str": current_department_str,
            "level_str": level_str,
            "group_str": group_str,
            "current_group_str": group_str,
            "wage": f"{self.wage:,.0f}",
            "performance_salary": f"{self.performance_salary:,.0f}",
            "performance_bonus": f"{self.performance_bonus:,.0f}",
            "shift_meal_allowance": f"{self.shift_meal_allowance:,.0f}",
            "phone_allowance": f"{self.phone_allowance:,.0f}",
            "fuel_allowance": f"{self.fuel_allowance:,.0f}",
            "travel_allowance": f"{self.travel_allowance:,.0f}",
            "new_salary": f"{self.salary:,.0f}",
            "old_salary": f"{self.current_salary:,.0f}",
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }

        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_dc_luong_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_print_appoint(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "01_QD_bo_nhiem.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.cur_position_id.name if self.cur_position_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_group_str = (
            f"{self.current_group_id.name}" if self.current_group_id else ""
        )
        current_department_str = (
            f"{self.current_department_id.name}" if self.current_department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        department_str = f"{self.department_id.name}" if self.department_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "group_str": group_str,
            "department_str": department_str,
            "current_group_str": current_group_str,
            "current_department_str": current_department_str,
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }

        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_bo_nhiem_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_print_concurrent(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "03_QD_kiem_nhiem.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.position_ids[0].name if self.position_ids else ""
        current_title = self.cur_position_id.name if self.cur_position_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_group_str = (
            f"{self.current_group_id.name}" if self.current_group_id else ""
        )
        current_department_str = (
            f"{self.current_department_id.name}" if self.current_department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        department_str = f"{self.department_id.name}" if self.department_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "group_str": group_str,
            "department_str": department_str,
            "current_group_str": current_group_str,
            "current_department_str": current_department_str,
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }
        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_kiem_nhiem_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_print_released(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "06_QD_mien_nhiem.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.cur_position_id.name if self.cur_position_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_group_str = (
            f"{self.current_group_id.name}" if self.current_group_id else ""
        )
        current_department_str = (
            f"{self.current_department_id.name}" if self.current_department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        department_str = f"{self.department_id.name}" if self.department_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "group_str": group_str,
            "department_str": department_str,
            "current_group_str": current_group_str,
            "current_department_str": current_department_str,
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }

        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_mien_nhiem_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_open_contract_appendix(self):
        self.ensure_one()
        return {
            "name": "Phụ lục hợp đồng",
            "type": "ir.actions.act_window",
            "res_model": "contract.appendix",
            "view_mode": "form",
            "view_id": self.env.ref(
                "sv_hr_custom.view_contract_appendix_wizard_form"
            ).id,
            "target": "new",
            "context": {
                "default_staff_transfer_id": self.id,
            },
        }

    def action_print_allowance(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "QD_phu_cap.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.job_id.name if self.job_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_department_str = (
            f"{self.department_id.name}" if self.department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "current_department_str": current_department_str,
            "level_str": level_str,
            "group_str": group_str,
            "current_group_str": group_str,
            "wage": f"{self.wage:,.0f}",
            "performance_salary": f"{self.performance_salary:,.0f}",
            "performance_bonus": f"{self.performance_bonus:,.0f}",
            "shift_meal_allowance": f"{self.shift_meal_allowance:,.0f}",
            "phone_allowance": f"{self.phone_allowance:,.0f}",
            "fuel_allowance": f"{self.fuel_allowance:,.0f}",
            "travel_allowance": f"{self.travel_allowance:,.0f}",
            "new_salary": f"{self.salary:,.0f}",
            "old_salary": f"{self.current_salary:,.0f}",
            "allowance": f"{self.suggested_allowance:,.0f}",
            "reason": self.content if self.content else "",
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }

        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_phu_cap_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    def action_print_social_ins_contribution(self):
        module_path = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            module_path, "..", "static", "template", "QD_muc_dong_bhxh.docx"
        )
        tpl = DocxTemplate(template_path)
        title = self.job_id.name
        current_title = self.job_id.name if self.job_id else ""
        current_level = level = ""
        current_level_str = (
            f"{self.cur_job_title_id.level_id.code}"
            if self.cur_job_title_id and self.cur_job_title_id.level_id
            else ""
        )
        current_department_str = (
            f"{self.department_id.name}" if self.department_id else ""
        )
        current_level = f"{current_level_str}"

        level_str = (
            f"{self.job_title_id.level_id.code}"
            if self.job_title_id and self.job_title_id.level_id
            else ""
        )
        group_str = f"{self.group_id.name}" if self.group_id else ""
        level = f"{level_str}"

        today = self.effective_date
        context = {
            "employee_name": self.employee_id.name,
            "employee_code": self.employee_id.employee_code,
            "current_title": current_title,
            "title": title,
            "current_level": current_level,
            "level": level,
            "name": self.name,
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "effective_date": self.effective_date.strftime("%d/%m/%Y")
            if self.effective_date
            else "",
            "current_department_str": current_department_str,
            "level_str": level_str,
            "group_str": group_str,
            "current_group_str": group_str,
            "wage": f"{self.wage:,.0f}",
            "performance_salary": f"{self.performance_salary:,.0f}",
            "performance_bonus": f"{self.performance_bonus:,.0f}",
            "shift_meal_allowance": f"{self.shift_meal_allowance:,.0f}",
            "phone_allowance": f"{self.phone_allowance:,.0f}",
            "fuel_allowance": f"{self.fuel_allowance:,.0f}",
            "travel_allowance": f"{self.travel_allowance:,.0f}",
            "new_salary": f"{self.total_salary:,.0f}",
            "old_salary": f"{self.contract_id.wage:,.0f}",
        }
        context = {
            k: html.escape(str(v)) if isinstance(v, str) else v
            for k, v in context.items()
        }

        tpl.render(context)

        temp_stream = io.BytesIO()
        tpl.save(temp_stream)
        temp_stream.seek(0)

        file_data = base64.b64encode(temp_stream.read())
        file_name = f"Quyet_dinh_dc_luong_{self.employee_id.name}.docx"

        attachment_id = self.env["ir.attachment"].create(
            {
                "name": file_name,
                "type": "binary",
                "datas": file_data,
                "res_model": self._name,
                "res_id": self.id,
                "mimetype": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }
        )

        return attachment_id.id

    @api.model
    def _set_prev_expiration(self, current):
        """Set expiration_date for the previous approved adjust_salary transfer of the same contract."""
        if not current.contract_id or not current.effective_date:
            return
        prev = self.sudo().search(
            [
                ("id", "!=", current.id),
                ("contract_id", "=", current.contract_id.id),
                ("type", "=", "adjust_salary"),
                ("state", "=", "approved"),
                ("effective_date", "<", current.effective_date),
            ],
            order="effective_date desc",
            limit=1,
        )
        if prev and (
            not prev.expiration_date
            or prev.expiration_date != (current.effective_date - relativedelta(days=1))
        ):
            prev.sudo().write(
                {"expiration_date": current.effective_date - relativedelta(days=1)}
            )

    def write(self, vals):
        was_state = {rec.id: rec.state for rec in self}
        was_type = {rec.id: rec.type for rec in self}
        if "state" in vals and vals["state"] == "approved":
            effective_date = vals.get("effective_date", self.effective_date)
            if effective_date <= date.today():
                self.set_approved()
        if "state" in vals and vals["state"] == "cancel" and self.state == "approved":
            raise ValidationError('Không được hủy phiếu "Đã phê duyệt"')
        res = super().write(vals)
        for rec in self:
            now_approved = rec.state == "approved"
            is_adjust = rec.type == "adjust_salary"
            if (
                is_adjust
                and now_approved
                and (
                    was_state.get(rec.id) != "approved"
                    or was_type.get(rec.id) != "adjust_salary"
                    or "effective_date" in vals
                )
            ):
                self._set_prev_expiration(rec)

        return res

    def _action_recompute_fields(self):
        self.compute_total_salary()
        self.compute_version()
        self._compute_possible_job_ids()

    def unlink(self):
        if self.env.user.has_group("base.group_system"):
            self.env["contract.salary.history"].search(
                [("transfer_id", "in", self.ids)]
            ).unlink()
            return super().unlink()
        for rec in self:
            if not self.env.user.has_group("base.group_system") and rec.state not in (
                "draft",
                "cancel",
            ):
                raise ValidationError(
                    'Chỉ được xóa bản ghi ở trạng thái "Nháp" và "Hủy"!'
                )
        return super().unlink()

    @api.model
    def get_staff_transfer(self, **kwargs):
        """
        API mobile gọi để lấy danh sách tờ trình hcns.
        """
        user_id = self._uid
        # employee = self.env['hr.employee'].sudo().search([('user_id', '=', user_id)], limit=1)
        offset = kwargs.get("offset", 0)
        limit = kwargs.get("limit", 50)
        date_from = kwargs.get("date_from")
        date_to = kwargs.get("date_to")
        state = kwargs.get("state")
        rec_type = kwargs.get("type")
        # approve_staff_transfer = kwargs.get('approve_staff_transfer', False)
        domain = []
        # if not approve_staff_transfer:
        #     domain.append(('employee_id', '=', employee.id))
        # else:
        visible_employee_ids = (
            self.env["hr.employee"].search([]).ids
        )  # ('id', '!=', employee.id)
        domain.append(("employee_id", "in", visible_employee_ids))
        if date_from:
            domain.append(("effective_date", ">=", date_from))
        if date_to:
            domain.append(("effective_date", "<=", date_to))
        if state:
            domain.append(("state", "=", state))
        if rec_type:
            domain.append(("type", "=", rec_type))
        need_approval = kwargs.get("need_approval", False)
        if need_approval:
            domain.append(("x_current_approver_ids", "in", [user_id]))

        records = self.search(
            domain, offset=offset, limit=limit, order="effective_date desc"
        )
        total_count = self.search_count(domain)
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_type = self.fields_get(["type"])["type"]
        selection_dict_type = dict(field_type["selection"])
        result = []

        for rec in records:
            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name,
                    "employee_code": rec.employee_id.employee_code,
                    "onboard_time": rec.onboard_time,
                    "content": rec.content if rec.content else "",
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "effective_date": rec.effective_date if rec.effective_date else "",
                    "current_salary": rec.current_salary if rec.current_salary else 0.0,
                    "type": rec.type if rec.type else "",
                    "label_type": selection_dict_type.get(rec.type, ""),
                }
            )
        return {
            "total": total_count,
            "offset": offset,
            "limit": limit,
            "records": result,
        }

    @api.model
    def get_staff_transfer_approval_progress(self, **kwargs):
        """
        API Mobile: Lấy tiến trình phê duyệt của một bản ghi Tờ trình HCNS
        """
        transfer_id = kwargs.get("id", 0)
        if not transfer_id:
            return {"error": "Thiếu ID Tờ trình HCNS."}
        transfer = self.browse(int(transfer_id))
        if not transfer.exists():
            return {"error": f"Không tìm thấy bản ghi với ID: {transfer_id}"}
        progress_model = self.env["approval.progress"]
        status_selection = dict(
            progress_model.fields_get(["progress_status"])["progress_status"][
                "selection"
            ]
        )

        approval_data = []
        for progress in transfer.x_approval_progress_ids:
            approval_data.append(
                {
                    "id": progress.id,
                    "step_approval_id": progress.step_approval_id.id
                    if progress.step_approval_id
                    else 0,
                    "step_name": progress.step_approval_id.name
                    if progress.step_approval_id
                    else "",
                    "description": progress.description if progress.description else "",
                    "status_code": progress.progress_status
                    if progress.progress_status
                    else "",
                    "status_label": status_selection.get(progress.progress_status, ""),
                    "approved_by_id": progress.approve_user_id.id
                    if progress.approve_user_id
                    else 0,
                    "approved_by_name": progress.approve_user_id.name
                    if progress.approve_user_id
                    else "",
                }
            )
        return {"approval_progress": approval_data}

    @api.model
    def get_staff_transfer_details(self, **kwargs):
        record_id = kwargs.get("id", 0)
        if not record_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")
        record = self.sudo().browse(record_id)
        if not record.exists():
            raise UserError(
                f"Không tìm thấy bản ghi Tờ trình HCNS với ID: {record_id}."
            )
        field_state = self.fields_get(["state"])["state"]
        selection_dict = dict(field_state["selection"])
        field_type = self.fields_get(["type"])["type"]
        selection_dict_type = dict(field_type["selection"])
        result = []
        for rec in record:
            buttons = []
            if rec.state == "draft":
                buttons.append("set_cancel")
            if rec.x_approval_btn == 4:
                buttons.append("approval_submit")
            if rec.x_approval_btn in (1, 2):
                buttons.append("approval_accept")
            if rec.x_approval_btn in (1, 3):
                buttons.append("approval_reject")

            result.append(
                {
                    "id": rec.id,
                    "name": rec.name if rec.name else "",
                    "employee_id": rec.employee_id.id,
                    "employee_name": rec.employee_id.name
                    if rec.employee_id.name
                    else "",
                    "employee_code": rec.employee_id.employee_code
                    if rec.employee_id.employee_code
                    else "",
                    "contract_id": rec.contract_id.id if rec.contract_id else 0,
                    "state": rec.state if rec.state else "",
                    "label_state": selection_dict.get(rec.state, ""),
                    "type": rec.type if rec.type else "",
                    "label_type": selection_dict_type.get(rec.type, ""),
                    "buttons": buttons,
                    "x_approval_btn": rec.x_approval_btn if rec.x_approval_btn else 0,
                    "onboard_time": rec.onboard_time,
                    "content": rec.content if rec.content else "",
                    "create_date": rec.create_date if rec.create_date else "",
                    "is_challenge": rec.is_challenge if rec.is_challenge else False,
                    "start_date": rec.start_date if rec.start_date else "",
                    "end_date": rec.end_date if rec.end_date else "",
                    "ceo_approved": rec.ceo_approved if rec.ceo_approved else False,
                    "current_company_id": rec.current_company_id.id
                    if rec.current_company_id
                    else 0,
                    "current_company_name": rec.current_company_id.name
                    if rec.current_company_id
                    else "",
                    "cur_area_category_id": rec.cur_area_category_id.id
                    if rec.cur_area_category_id
                    else 0,
                    "cur_area_category_name": rec.cur_area_category_id.name
                    if rec.cur_area_category_id
                    else "",
                    "current_division": rec.current_division.id
                    if rec.current_division
                    else 0,
                    "current_division_name": rec.current_division.name
                    if rec.current_division
                    else "",
                    "current_department_id": rec.current_department_id.id
                    if rec.current_department_id
                    else 0,
                    "current_department_name": rec.current_department_id.name
                    if rec.current_department_id
                    else "",
                    "current_group_id": rec.current_group_id.id
                    if rec.current_group_id
                    else 0,
                    "current_group_name": rec.current_group_id.name
                    if rec.current_group_id
                    else "",
                    "cur_job_title_id": rec.cur_job_title_id.id
                    if rec.cur_job_title_id
                    else 0,
                    "cur_job_title_name": rec.cur_job_title_id.name
                    if rec.cur_job_title_id
                    else "",
                    "cur_position_id": rec.cur_position_id.id
                    if rec.cur_position_id
                    else 0,
                    "cur_position_name": rec.cur_position_id.name
                    if rec.cur_position_id
                    else "",
                    "cur_level_id": rec.cur_level_id.id if rec.cur_level_id else 0,
                    "cur_level_name": rec.cur_level_id.code if rec.cur_level_id else "",
                    "current_parent_id": rec.current_parent_id.id
                    if rec.current_parent_id
                    else 0,
                    "current_parent_name": rec.current_parent_id.name
                    if rec.current_parent_id
                    else "",
                    "current_coach_id": rec.current_coach_id.id
                    if rec.current_coach_id
                    else 0,
                    "current_coach_name": rec.current_coach_id.name
                    if rec.current_coach_id
                    else "",
                    "current_salary": rec.current_salary if rec.current_salary else 0.0,
                    "company_name": rec.company_id.name if rec.company_id else "",
                    "company_id": rec.company_id.id if rec.company_id else 0,
                    "area_category_name": rec.area_category_id.name
                    if rec.area_category_id
                    else "",
                    "area_category_id": rec.area_category_id.id
                    if rec.area_category_id
                    else 0,
                    "division_name": rec.division.name if rec.division else "",
                    "division": rec.division.id if rec.division else 0,
                    "department_name": rec.employee_id.department_id.name
                    if rec.employee_id.department_id
                    else "",
                    "department_id": rec.employee_id.department_id.id
                    if rec.employee_id.department_id
                    else 0,
                    "group_name": rec.employee_id.group_id.name
                    if rec.employee_id.group_id
                    else "",
                    "group_id": rec.employee_id.group_id.id
                    if rec.employee_id.group_id
                    else 0,
                    "job_name": rec.employee_id.job_id.name
                    if rec.employee_id.job_id
                    else "",
                    "job_id": rec.employee_id.job_id.id
                    if rec.employee_id.job_id
                    else 0,
                    "job_title_name": rec.job_title_id.name if rec.job_title_id else "",
                    "job_title_id": rec.job_title_id.id if rec.job_title_id else 0,
                    "level_name": rec.level_id.code if rec.level_id else "",
                    "level_id": rec.level_id.id if rec.level_id else 0,
                    "parent_name": rec.parent_id.name if rec.parent_id else "",
                    "parent_id": rec.parent_id.id if rec.parent_id else 0,
                    "coach_name": rec.coach_id.name if rec.coach_id else "",
                    "coach_id": rec.coach_id.id if rec.coach_id else 0,
                    "suggested_allowance": rec.suggested_allowance
                    if rec.suggested_allowance
                    else 0.0,
                    "salary": rec.salary if rec.salary else 0.0,
                    "effective_date": rec.effective_date if rec.effective_date else "",
                    "expiration_date": rec.expiration_date
                    if rec.expiration_date
                    else "",
                    "hr_note": rec.hr_note if rec.hr_note else "",
                    "note": rec.note if rec.note else "",
                    "wage": rec.wage if rec.wage else 0.0,
                    "performance_salary": rec.performance_salary
                    if rec.performance_salary
                    else 0.0,
                    "shift_meal_allowance": rec.shift_meal_allowance
                    if rec.shift_meal_allowance
                    else 0.0,
                    "fuel_allowance": rec.fuel_allowance if rec.fuel_allowance else 0.0,
                    "phone_allowance": rec.phone_allowance
                    if rec.phone_allowance
                    else 0.0,
                    "travel_allowance": rec.travel_allowance
                    if rec.travel_allowance
                    else 0.0,
                    "performance_bonus": rec.performance_bonus
                    if rec.performance_bonus
                    else 0.0,
                    "negotiable_income": rec.negotiable_income
                    if rec.negotiable_income
                    else 0.0,
                    "computer_allowance": rec.computer_allowance
                    if rec.computer_allowance
                    else 0.0,
                    "tools_allowance": rec.tools_allowance
                    if rec.tools_allowance
                    else 0.0,
                    "total_salary": rec.total_salary if rec.total_salary else 0.0,
                    "concurrent_allowance": rec.concurrent_allowance
                    if rec.concurrent_allowance
                    else 0.0,
                    "special_allowance": rec.special_allowance
                    if rec.special_allowance
                    else 0.0,
                    "cashier_allowance": rec.cashier_allowance
                    if rec.cashier_allowance
                    else 0.0,
                    "overtime_allowance": rec.overtime_allowance
                    if rec.overtime_allowance
                    else 0.0,
                    "accommodation_allowance": rec.accommodation_allowance
                    if rec.accommodation_allowance
                    else 0.0,
                    "road_allowance": rec.road_allowance if rec.road_allowance else 0.0,
                    "night_shift_allowance": rec.night_shift_allowance
                    if rec.night_shift_allowance
                    else 0.0,
                    "other_one_allowance": rec.other_one_allowance
                    if rec.other_one_allowance
                    else 0.0,
                    "other_two_allowance": rec.other_two_allowance
                    if rec.other_two_allowance
                    else 0.0,
                    "other_three_allowance": rec.other_three_allowance
                    if rec.other_three_allowance
                    else 0.0,
                    "reject_reason": rec.reject_reason if rec.reject_reason else "",
                }
            )
        return {"records": result}

    @api.model
    def app_delete_staff_transfer(self, **kwargs):
        rec_id = kwargs.get("id", 0)
        if not rec_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")
        rec = self.browse(rec_id)
        if not rec.exists():
            raise UserError(f"Không tìm thấy Tờ trình HCNS với ID: {rec_id}.")
        try:
            rec.unlink()
        except Exception as e:
            raise ValidationError(f"Không thể xóa Tờ trình HCNS. Lỗi: {str(e)}") from e

        return {"status": "success", "message": "Xóa Tờ trình HCNS thành công."}

    @api.model
    def create_or_update_staff_transfer(self, **kwargs):
        """
        API Mobile: tạo/cập nhật tờ trình HCNS.
        """
        user_id = self._uid
        employee = (
            self.env["hr.employee"].sudo().search([("user_id", "=", user_id)], limit=1)
        )
        if not employee:
            raise ValidationError(
                "Không tìm thấy nhân viên tương ứng với tài khoản đăng nhập."
            )

        vals = kwargs.copy()
        rec_id = vals.get("id")
        try:
            if not rec_id or rec_id == 0:
                if "employee_id" not in vals:
                    vals["employee_id"] = employee.id
                rec = self.sudo().create(vals)
                # rec.sudo().approval_submit()
            else:
                existing = self.sudo().browse(rec_id)
                if existing:
                    if "id" in vals:
                        vals.pop("id")
                    # if existing.state not in ('draft', 'waiting'):
                    #     raise ValidationError("Chỉ có thể cập nhật tờ trình ở trạng thái Dự thảo hoặc Chờ duyệt.")
                    existing.sudo().write(vals)
                    rec = existing
                else:
                    raise ValidationError(
                        f"Không tồn tại tờ trình HCNS với ID {rec_id}."
                    )
        except Exception as exc:
            raise ValidationError(
                f"Lỗi khi tạo hoặc cập nhật tờ trình HCNS. {exc}"
            ) from exc

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def app_approval_submit(self, **kwargs):
        """
        API Mobile: Trình duyệt Tờ trình HCNS
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")

        leave = self.sudo().browse(rec_id)
        if not leave:
            raise ValidationError(f"Không tồn tại Tờ trình HCNS với ID {rec_id}.")
        if leave.state != "draft":
            raise ValidationError("Không thể Trình duyệt đơn này.")
        leave.approval_submit()
        self.env.invalidate_all()

        return {
            "id": leave.id,
            "state": leave.state,
            "name": leave.name,
        }

    @api.model
    def app_approval_accept(self, **kwargs):
        """
        API Mobile: Duyệt Tờ trình HCNS
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")

        rec = self.sudo().browse(rec_id)
        if not rec:
            raise ValidationError(f"Không tồn tại Tờ trình HCNS với ID {rec_id}.")
        if rec.state != "waiting":
            raise ValidationError(
                "Chỉ có thể duyệt Tờ trình HCNS ở trạng thái Chờ duyệt."
            )
        rec.sudo().approval_accept()
        self.env.invalidate_all()

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def app_approval_reject(self, **kwargs):
        """
        API Mobile: Từ chối Tờ trình HCNS
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")
        rec = self.sudo().browse(rec_id)
        if not rec:
            raise ValidationError(f"Không tồn tại Tờ trình HCNS với ID {rec_id}.")
        if rec.state != "waiting":
            raise ValidationError(
                "Chỉ có thể từ chối Tờ trình HCNS ở trạng thái Chờ duyệt."
            )
        rec.sudo().approval_reject()
        self.env.invalidate_all()

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def app_cancel(self, **kwargs):
        """
        API Mobile: Hủy Tờ trình HCNS
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")
        rec = self.sudo().browse(rec_id)
        if not rec:
            raise ValidationError(f"Không tồn tại Tờ trình HCNS với ID {rec_id}.")
        if rec.state == "approved":
            raise ValidationError(
                "Chỉ có thể hủy Tờ trình HCNS khác trạng thái Đã duyệt."
            )
        rec.sudo().set_cancel()
        self.env.invalidate_all()

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }

    @api.model
    def app_draft(self, **kwargs):
        """
        API Mobile: Chuyển Tờ trình HCNS về trạng thái Dự thảo
        """
        vals = kwargs.copy()
        rec_id = vals.get("id")
        if not rec_id:
            raise ValidationError("Thiếu ID Tờ trình HCNS.")
        rec = self.sudo().browse(rec_id)
        if not rec:
            raise ValidationError(f"Không tồn tại Tờ trình HCNS với ID {rec_id}.")

        rec.sudo().draft()
        self.env.invalidate_all()

        return {
            "id": rec.id,
            "state": rec.state,
            "name": rec.name,
        }
