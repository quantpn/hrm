import base64
from odoo import models, fields, api, _
from datetime import datetime, date, timedelta
from dateutil.relativedelta import relativedelta
from calendar import monthrange
from odoo.exceptions import UserError, ValidationError


class HrContract(models.Model):
    _inherit = "hr.version"

    staff_in_charge_ids = fields.Many2many("hr.employee", string="Person in charge")
    contract_expiration = fields.Integer("Warning contract expiration", default=7)
    official_contract = fields.Boolean(
        "Official Contract", compute="_compute_official_contract", store=True
    )
    contract_warning = fields.Boolean(
        "Contract expiry soon", default=False, store=True
    )  # compute='_compute_warning_date',
    job_position_id = fields.Many2one(
        related="employee_id.job_position_id", string="Job Position", store=True
    )
    group_id = fields.Many2one(
        "sv.employee.group", related="employee_id.group_id", string="Nhóm/ Chi nhánh"
    )
    name = fields.Char(
        "Contract Reference", required=False, readonly=False, tracking=True, copy=False
    )
    wage = fields.Monetary(
        "Wage",
        required=False,
        tracking=True,
        default=0,
        help="Employee's monthly gross wage.",
    )
    company_union_id = fields.Many2one(
        "company.union",
        string="Company Union",
        compute="_compute_union_addendum",
        store=True,
    )
    union_fee = fields.Monetary(
        "Union Fee", related="company_union_id.value_allowance", store=True
    )
    contract_addendum_id = fields.Many2one(
        "hr.contract.addendum",
        string="Contract Addendum",
        compute="_compute_union_addendum",
        store=True,
    )
    parking_ticket = fields.Monetary("Parking Ticket", tracking=True)
    performance_salary = fields.Monetary("Lương hiệu suất", tracking=True)
    shift_meal_allowance = fields.Monetary("Hỗ trợ ăn ca", tracking=True)
    fuel_allowance = fields.Monetary("Hỗ trợ xăng xe", tracking=True)
    phone_allowance = fields.Monetary("Hỗ trợ điện thoại", tracking=True)
    travel_allowance = fields.Monetary("Hỗ trợ đi lại", tracking=True)
    performance_bonus = fields.Monetary("Thưởng hiệu quả công việc", tracking=True)

    computer_allowance = fields.Monetary("Phụ cấp máy tính", tracking=True)
    tools_allowance = fields.Monetary("Phụ cấp CCDC khác", tracking=True)
    concurrent_allowance = fields.Monetary("Phụ cấp kiêm nhiệm", tracking=True)
    night_shift_allowance = fields.Monetary("Phụ cấp ca đêm", tracking=True)
    accommodation_allowance = fields.Monetary("Phụ cấp lưu trú", tracking=True)
    cashier_allowance = fields.Monetary("Phụ cấp thu ngân", tracking=True)
    road_allowance = fields.Monetary("Phụ cấp cung đường", tracking=True)
    special_allowance = fields.Monetary("Phụ cấp đặc thù", tracking=True)
    overtime_allowance = fields.Monetary("Phụ cấp tăng ca", tracking=True)
    other_one_allowance = fields.Monetary("Phụ cấp khác 1", tracking=True)
    other_two_allowance = fields.Monetary("Phụ cấp khác 2", tracking=True)
    other_three_allowance = fields.Monetary("Phụ cấp khác 3", tracking=True)

    allowance_line_ids = fields.Many2many(
        "hr.allowance.line", string="Allowance", compute="_compute_allowance"
    )
    salary_history_ids = fields.One2many(
        "contract.salary.history", "contract_id", "Lịch sử điều chỉnh lương"
    )
    time_contract = fields.Selection(
        [
            ("1", "30 ngày"),
            ("2", "60 ngày"),
            ("6", "6 tháng"),
            ("12", "12 tháng"),
            ("24", "24 tháng"),
            ("36", "36 tháng"),
            ("unlimit", "Không xác định thời hạn"),
        ],
        "Thời hạn hợp đồng",
        default="1",
    )
    trial_salary_rate = fields.Float(
        "Tỷ lệ lương thử việc (%)",
        help="Tỷ lệ phần trăm lương thử việc so với lương chính thức",
        tracking=True,
    )
    kpi_type = fields.Selection(
        [
            ("no", "Chưa triển khai"),
            ("daily", "Triển khai theo ngày"),
            ("monthly", "Triển khai theo tháng"),
        ],
        "Triển khai KPIs",
        default="no",
        tracking=True,
    )
    tax_form = fields.Selection(
        [("tax_0", "0%"), ("tax_10", "10%"), ("progressive", "Lũy tiến")],
        string="Hình thức tính thuế",
        default="tax_0",
        tracking=True,
    )
    date_end = fields.Date(
        "Ngày hết hạn hợp đồng", compute="compute_date_end", store=True, readonly=False
    )
    is_service_contract = fields.Boolean(
        "Hợp đồng dịch vụ",
        help="Đánh dấu hợp đồng này là hợp đồng dịch vụ",
        compute="compute_is_service_contract",
    )
    trial_date_start = fields.Date(
        "Ngày bắt đầu thử việc",
        help="Ngày bắt đầu thử việc áp dụng cho hợp đồng dịch vụ",
    )
    trial_date_end = fields.Date(
        "Ngày hết hạn thử việc",
        help="Ngày hết hạn thử việc áp dụng cho hợp đồng dịch vụ",
    )
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên"
    )
    old_contract_id = fields.Many2one(
        "hr.version",
        string="Hợp đồng cũ",
        help="Hợp đồng cũ của nhân viên, dùng để tạo hợp đồng mới",
        tracking=True,
    )
    process_contract = fields.Boolean(
        "HĐ đã được xử lí",
    )
    trade_union = fields.Boolean(
        "Tham gia công đoàn",
    )
    terminate_contract_date = fields.Date(
        "Ngày thanh lý hợp đồng", help="Ngày thanh lý hợp đồng", tracking=True
    )
    household_id = fields.Many2one(
        related="employee_id.household_id", string="Hộ kinh doanh", tracking=True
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
    standard_work = fields.Selection(
        [
            ("cc01", "Công chuẩn nghỉ 2 ngày trong tháng"),
            ("cc02", "Công chuẩn nghỉ 4 ngày trong tháng"),
            ("cc03", "Công chuẩn nghỉ chủ nhật"),
            ("cc04", "Công chuẩn nghỉ chiều thứ 7, CN"),
            ("cc05", "Công chuẩn nghỉ thứ 7, CN"),
        ],
        string="Công chuẩn",
        tracking=True,
    )
    standard_work_ids = fields.One2many(
        "contract.standard.work", "contract_id", string="Công chuẩn"
    )
    show_salary_info = fields.Boolean(compute="_compute_show_salary_info")

    def _compute_show_salary_info(self):
        user = self.env.user
        is_privileged = (
            user.has_group("base.group_system")
            or user.has_group("sv_security.sv_hr_manager")
            or user.has_group("sv_security.sv_director")
        )
        is_cb_manager = user.has_group("sv_security.sv_c_and_b_manager")
        for contract in self:
            if is_privileged:
                contract.show_salary_info = True
            elif is_cb_manager:
                area = contract.employee_id.area_category_id
                if area and user.id in area.cb_manager_user_ids.ids:
                    contract.show_salary_info = True
                else:
                    contract.show_salary_info = False
            else:
                contract.show_salary_info = False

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

    @api.onchange("old_contract_id")
    def onchange_old_contract_id(self):
        if self.old_contract_id:
            self.department_id = self.old_contract_id.department_id
            self.job_id = self.old_contract_id.job_id
            self.contract_type_id = self.old_contract_id.contract_type_id

            self.wage_type = self.old_contract_id.wage_type
            self.schedule_pay = self.old_contract_id.schedule_pay
            self.wage = self.old_contract_id.wage
            self.performance_salary = self.old_contract_id.performance_salary
            self.shift_meal_allowance = self.old_contract_id.shift_meal_allowance
            self.tools_allowance = self.old_contract_id.tools_allowance
            self.concurrent_allowance = self.old_contract_id.concurrent_allowance
            self.special_allowance = self.old_contract_id.special_allowance
            self.cashier_allowance = self.old_contract_id.cashier_allowance
            self.overtime_allowance = self.old_contract_id.overtime_allowance
            self.fuel_allowance = self.old_contract_id.fuel_allowance
            self.phone_allowance = self.old_contract_id.phone_allowance
            self.travel_allowance = self.old_contract_id.travel_allowance
            self.performance_bonus = self.old_contract_id.performance_bonus
            self.computer_allowance = self.old_contract_id.computer_allowance
            self.accommodation_allowance = self.old_contract_id.accommodation_allowance
            self.road_allowance = self.old_contract_id.road_allowance
            self.night_shift_allowance = self.old_contract_id.night_shift_allowance
            self.other_one_allowance = self.old_contract_id.other_one_allowance
            self.other_two_allowance = self.old_contract_id.other_two_allowance
            self.other_three_allowance = self.old_contract_id.other_three_allowance

    @api.onchange("is_service_contract", "date_start")
    def _onchange_service_contract(self):
        if self.is_service_contract and self.date_start:
            self.trial_date_start = self.date_start
        else:
            self.trial_date_start = False

    @api.depends("contract_type_id")
    def compute_is_service_contract(self):
        for rec in self:
            rec.is_service_contract = rec.contract_type_id.code in (
                "HDDV",
                "Hợp đồng dịch vụ",
            )

    @api.onchange("trial_date_start")
    def onchange_trial_date_start(self):
        if self.trial_date_start:
            self.trial_date_end = self.trial_date_start + relativedelta(days=29)

    @api.constrains("name")
    def _check_unique_name(self):
        for record in self:
            if record.name:
                # Tìm hợp đồng khác có cùng name
                duplicate = self.search(
                    [("name", "=", record.name), ("id", "!=", record.id)], limit=1
                )
                if duplicate:
                    raise ValidationError("Tên hợp đồng phải là duy nhất.")

    def count_standard_work(self, contract_id=None, month=None, year=None):
        today = date.today()
        month = month or today.month
        year = year or today.year
        days_in_month = monthrange(year, month)[1]
        all_days = [date(year, month, day) for day in range(1, days_in_month + 1)]
        num_sundays = sum(1 for d in all_days if d.weekday() == 6)
        num_saturdays = sum(1 for d in all_days if d.weekday() == 5)

        result = {}
        contracts = []
        contracts = (
            self.env["hr.version"].browse(contract_id)
            if contract_id
            else self.env["hr.version"].search([])
        )

        for rec in contracts:
            custom_standard = rec.standard_work_ids.filtered(
                lambda sw: int(sw.month) == month and sw.year == year
            )
            if custom_standard:
                result[rec.id] = custom_standard[0].standard_work
                continue
            if not rec.standard_work:
                continue
            if rec.standard_work == "cc01":
                standard_work = days_in_month - 2
            elif rec.standard_work == "cc02":
                standard_work = days_in_month - 4
            elif rec.standard_work == "cc03":
                standard_work = days_in_month - num_sundays
            elif rec.standard_work == "cc04":
                standard_work = days_in_month - (num_saturdays / 2 + num_sundays)
            elif rec.standard_work == "cc05":
                standard_work = days_in_month - (num_saturdays + num_sundays)
            else:
                standard_work = 0
            result[rec.id] = max(standard_work, 0)

        return result

    @api.onchange("employee_id")
    def _onchange_employee_id_fill_related(self):
        for contract in self.filtered("employee_id"):
            contract.job_id = contract.employee_id.job_id
            contract.department_id = contract.employee_id.department_id
            contract.resource_calendar_id = contract.employee_id.resource_calendar_id
            contract.company_id = contract.employee_id.company_id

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

    def _cron_check_terminate_contracts(self):
        """Cron job: tự động đóng HĐ nếu đến ngày thanh lý"""
        today = date.today()
        contracts = self.search(
            [("state", "=", "open"), ("terminate_contract_date", "=", today)]
        )
        for contract in contracts:
            contract.state = "close"
            contract.employee_id.work_status = "quited"
            contract.employee_id.parent_id = False
            contract.employee_id.coach_id = False

    @api.constrains("employee_id", "state", "kanban_state", "date_start", "date_end")
    def _check_current_contract(self):
        """Bỏ qua check trùng của base, check trùng bằng hàm _check_time_contract_unique"""
        return

    @api.depends("date_start", "time_contract", "contract_type_id")
    def compute_date_end(self):
        for rec in self:
            rec.date_end = False
            if not rec.date_start or not rec.time_contract:
                continue
            if rec.time_contract == "unlimit":
                rec.date_end = False
                continue
            try:
                if (
                    rec.contract_type_id
                    and rec.contract_type_id.code_contract_type == "trial"
                ):
                    if rec.time_contract in ("1", "2"):
                        rec.date_end = (
                            rec.date_start
                            + relativedelta(days=int(rec.time_contract) * 30)
                            - timedelta(days=1)
                        )
                    else:
                        rec.date_end = (
                            rec.date_start
                            + relativedelta(months=int(rec.time_contract))
                            - timedelta(days=1)
                        )
                else:
                    if rec.time_contract in ("1", "2"):
                        temp_date = (
                            rec.date_start
                            + relativedelta(days=int(rec.time_contract) * 30)
                            - timedelta(days=1)
                        )
                        rec.date_end = temp_date
                    else:
                        temp_date = (
                            rec.date_start
                            + relativedelta(months=int(rec.time_contract))
                            - timedelta(days=1)
                        )
                        last_day = monthrange(temp_date.year, temp_date.month)[1]
                        rec.date_end = date(temp_date.year, temp_date.month, last_day)
            except (ValueError, TypeError):
                rec.date_end = False

    @api.depends("job_position_id", "department_id", "employee_id")
    def _compute_union_addendum(self):
        department_ids = self.mapped("department_id").ids
        job_position_ids = self.mapped("job_position_id").ids

        company_union_ids = self.env["company.union"].search(
            [
                ("department_ids", "in", department_ids),
                ("job_position_ids", "in", job_position_ids),
            ]
        )

        contract_addendum_ids = self.env["hr.contract.addendum"].search(
            [
                ("department_id", "in", department_ids),
                ("job_position_id", "in", job_position_ids),
            ]
        )

        for record in self:
            record.company_union_id = False
            record.contract_addendum_id = False

            if record.job_position_id and record.department_id:
                matching_union = company_union_ids.filtered(
                    lambda u, rec=record: (
                        rec.department_id in u.department_ids
                        and rec.job_position_id in u.job_position_ids
                    )
                )
                record.company_union_id = matching_union.id if matching_union else False

                matching_addendum = contract_addendum_ids.filtered(
                    lambda a, rec=record: (
                        rec.department_id == a.department_id
                        and rec.job_position_id == a.job_position_id
                        and rec.employee_id.area_selection == a.area_selection
                    )
                )
                record.contract_addendum_id = (
                    matching_addendum.id if matching_addendum else False
                )

    @api.depends("contract_type_id")
    def _compute_official_contract(self):
        for record in self:
            record.official_contract = (
                record.contract_type_id.code_contract_type == "official"
            )

    # @api.depends('date_end', 'contract_expiration')
    # def _compute_warning_date(self):
    #     for contract in self:
    #         if contract.state == 'open':
    #             if not contract.date_end:
    #                 contract.contract_warning = False
    #                 continue
    #             date_end = datetime.combine(contract.date_end, datetime.min.time())
    #             today = datetime.today()
    #             contract.contract_warning = (date_end - today).days <= contract.contract_expiration

    # @api.depends('contract_date_end', 'contract_expiration', 'active', 'contract_date_start')
    # def _compute_warning_date(self):
    #     today = fields.Date.today()
    #     for record in self:
    #         # Kiểm tra xem phiên bản có đang trong thời gian hiệu lực không
    #         # Thay thế cho state == 'open'
    #         is_running = (
    #                 record.active and
    #                 record.contract_date_start and record.contract_date_start <= today and
    #                 (not record.contract_date_end or record.contract_date_end >= today)
    #         )
    #
    #         if is_running and record.contract_date_end:
    #             # Tính số ngày còn lại đến khi hết hạn
    #             # Odoo Date fields hỗ trợ trừ trực tiếp ra object timedelta
    #             remaining_days = (record.contract_date_end - today).days
    #             # Nếu số ngày còn lại nhỏ hơn hoặc bằng ngưỡng cảnh báo thì bật True
    #             record.contract_warning = remaining_days <= record.contract_expiration
    #         else:
    #             # Nếu là hợp đồng vô thời hạn hoặc không phải bản đang chạy thì tắt cảnh báo
    #             record.contract_warning = False

    def action_popup_draft_contract(self):
        return {
            "name": "Tạo hợp đồng mới",
            "type": "ir.actions.act_window",
            "context": {
                "default_employee_id": self.employee_id.id,
                "default_old_contract_id": self.id,
            },
            "res_model": "contract.official.draft",
            "view_mode": "form",
            "target": "new",
        }

    def action_popup_terminate_contract(self):
        return {
            "name": "Thanh lý hợp đồng",
            "type": "ir.actions.act_window",
            "context": {
                "default_contract_id": self.id,
            },
            "res_model": "contract.termination",
            "view_mode": "form",
            "target": "new",
        }

    def action_create_leave_allocation(self):
        pass

    def action_print_official_contract(self):
        contract_type = self.contract_type_id.code_contract_type
        if self.employee_id.department_id.contract_template in ["office", "purchase"]:
            template_north = self.env.ref(
                "sv_hr_contract.north_official_contract_purchase_office_action"
            )
            template_south = self.env.ref(
                "sv_hr_contract.south_official_contract_purchase_office_action"
            )
        elif self.employee_id.department_id.contract_template in ["stock", "business"]:
            template_north = self.env.ref(
                "sv_hr_contract.north_official_contract_action"
            )
            template_south = self.env.ref(
                "sv_hr_contract.south_official_contract_action"
            )
        else:
            raise UserError(_("Please select an official contract."))

        report_actions = {"1": template_north, "2": template_south}

        if contract_type == "official":
            report_action = report_actions.get(self.employee_id.area_selection)
            if not report_action:
                raise UserError(_("Please select the area for the employee"))
            return report_action.report_action(self)

        if contract_type == "trial":
            report_trial_action = {
                "1": self.env.ref("sv_hr_contract.north_trial_contract_action"),
                "2": self.env.ref("sv_hr_contract.south_trial_contract_action"),
            }
            report_trial_action = report_trial_action.get(
                self.employee_id.area_selection
            )
            if not report_trial_action:
                raise UserError(_("Please select the area for the employee"))
            return report_trial_action.report_action(self)

        raise UserError(
            _("Contract template not found due to contract type not specified")
        )

    def generate_pdf_report(self):
        contract_type = self.contract_type_id.code_contract_type
        if contract_type == "official":
            pdf_content, _report_type = self.env["ir.actions.report"]._render_qweb_pdf(
                "sv_hr_contract.action_report_official_contract", self.id
            )
            return pdf_content
        if contract_type == "trial":
            pdf_content, _report_type = self.env["ir.actions.report"]._render_qweb_pdf(
                "sv_hr_contract.action_report_trial_contract", self.id
            )
            return pdf_content
        raise UserError(
            _("Contract template not found due to contract type not specified")
        )

    def get_data_employee(self):
        today = datetime.today()
        com_branch_north = self.env["company.branch.config"].search(
            [("area_selection", "=", "north")], limit=1
        )
        com_branch_south = self.env["company.branch.config"].search(
            [("area_selection", "=", "south")], limit=1
        )

        morning_work = self.resource_calendar_id.attendance_ids.filtered(
            lambda r: r.day_period == "morning"
        )
        afternoon_work = self.resource_calendar_id.attendance_ids.filtered(
            lambda r: r.day_period == "afternoon"
        )
        morning_work = morning_work[0] if morning_work else None
        afternoon_work = afternoon_work[0] if afternoon_work else None

        def float_to_time_string(hour_float):
            if not hour_float:
                return ""
            hour = int(hour_float)
            minute = int((hour_float - hour) * 60)
            return f"{hour:02d}:{minute:02d}"

        match self.employee_id.area_selection:
            case "1":
                com_tax = com_branch_north.tax_code
                com_address = com_branch_north.head_office
                com_represent = com_branch_north.legal_emp_id.name
                com_represent_position = com_branch_north.hr_job_position_id.name
            case "2":
                com_tax = com_branch_south.tax_code
                com_address = com_branch_south.head_office
                com_represent = com_branch_south.legal_emp_id.name
                com_represent_position = com_branch_south.hr_job_position_id.name
            case _:
                com_tax = ""
                com_address = ""
                com_represent = ""
                com_represent_position = ""

        if (
            not com_tax
            or not com_address
            or not com_represent
            or not com_represent_position
        ):
            raise UserError(
                _("Please configure the company branch information in the system")
            )

        return {
            "area_position": "Hà Nội"
            if self.employee_id.area_selection == "1"
            else "TP. HCM"
            if self.employee_id.area_selection == "2"
            else "",
            "contract_number": self.name or "",
            "day": today.day,
            "month": today.month,
            "year": today.year,
            "company_name": self.company_id.name.upper()
            if self.company_id.name
            else "",
            "com_address": com_address,
            "com_tax": com_tax,
            "com_represent": com_represent,
            "com_represent_position": com_represent_position,
            "employee": self.employee_id.name or "",
            "birthday": self.employee_id.birthday.strftime("%d/%m/%Y")
            if self.employee_id.birthday
            else "",
            "id_employee": self.employee_id.identification_id or "",
            "date_provide": self.employee_id.date_provide.strftime("%d/%m/%Y")
            if self.employee_id.date_provide
            else "",
            "area_provide": self.employee_id.area_provide or "",
            "address_now": self.employee_id.address_now or "",
            "employee_phone": self.employee_id.private_phone or "",
            "department": self.department_id.name or "",
            "job_position": self.job_id.name or "",
            "date_start": self.date_start.strftime("%d/%m/%Y")
            if self.date_start
            else "",
            "date_end": self.date_end.strftime("%d/%m/%Y") if self.date_end else "",
            "rank_month": (
                (self.date_end.year - self.date_start.year) * 12
                + self.date_end.month
                - self.date_start.month
            )
            if self.date_end and self.date_start
            else "0",
            "morning_from": float_to_time_string(morning_work.hour_from),
            "morning_to": float_to_time_string(morning_work.hour_to),
            "afternoon_from": float_to_time_string(afternoon_work.hour_from),
            "afternoon_to": float_to_time_string(afternoon_work.hour_to),
        }

    def get_data_svn_contract(self):
        today = self.date_start if self.date_start else datetime.today()
        nationality = (
            self.employee_id.country_id.name
            if self.employee_id.country_id
            else "Việt Nam"
        )
        currency = self.env.company.currency_id
        amount_in_words = currency.amount_to_text(self.wage)
        gender_value = self.employee_id.gender  # ví dụ: 'male' hoặc 'female'
        gender_label = dict(
            self.env["hr.employee"].fields_get(allfields=["gender"])["gender"][
                "selection"
            ]
        ).get(gender_value)
        contract_time = dict(self._fields["time_contract"].selection).get(
            self.time_contract
        )
        gender = gender_label if gender_label else ""
        contract_type = self.contract_type_id.name
        number_contract = self.name if self.name else ""

        return {
            "employee_code": self.employee_id.employee_code or "",
            "day": f"{today.day:02d}",
            "month": f"{today.month:02d}",
            "year": today.year,
            "sign_number": 1,
            "employee": self.employee_id.name or "",
            "nationality": nationality,
            "birthday": self.employee_id.birthday.strftime("%d/%m/%Y")
            if self.employee_id.birthday
            else "",
            "gender": gender,
            "id_employee": self.employee_id.identification_id or "",
            "department": self.department_id.name if self.department_id else "",
            "job_position": self.job_id.name if self.job_id else "",
            "contract_type": contract_type,
            "number_contract": number_contract,
            "date_provide": self.employee_id.date_provide.strftime("%d/%m/%Y")
            if self.employee_id.date_provide
            else "",
            "area_provide": self.employee_id.area_provide or "",
            "address_permanent": self.employee_id.place_of_birth or "",
            "address_now": self.employee_id.address_now or "",
            "employee_phone": self.employee_id.mobile_phone or "",
            "employee_email": self.employee_id.private_email
            or "",  # self.employee_id.work_email
            "contract_time": contract_time,
            "contract_start": self.date_start.strftime("%d/%m/%Y")
            if self.date_start
            else "",
            "count_report": "1",
            "service_start": self.date_start.strftime("%d/%m/%Y")
            if self.date_start
            else "",
            "service_end": self.date_end.strftime("%d/%m/%Y") if self.date_end else "",
            "service_price": f"{self.wage or 0.0:,.0f}".replace(",", "."),
            "basic_salary": f"{self.wage or 0.0:,.0f}".replace(",", "."),
            "amount_in_words": amount_in_words.replace("Dong", "Đồng")
            if amount_in_words
            else "",
            "area_position": "Hà Nội"
            if self.employee_id.area_selection == "1"
            else "TP. HCM"
            if self.employee_id.area_selection == "2"
            else "",
            "contract_number": self.name or "",
            "company_name": self.company_id.name.upper()
            if self.company_id.name
            else "",
            "date_start": self.date_start.strftime("%d/%m/%Y")
            if self.date_start
            else "",
            "date_end": self.date_end.strftime("%d/%m/%Y") if self.date_end else "",
            "rank_month": (
                (self.date_end.year - self.date_start.year) * 12
                + self.date_end.month
                - self.date_start.month
            )
            if self.date_end and self.date_start
            else "0",
        }

    def button_send_mail(self):
        pdf_content = self.generate_pdf_report()

        attachment = self.env["ir.attachment"].create(
            {
                "name": f"Hợp đồng chính thức_{self.employee_id.name}.pdf",
                "type": "binary",
                "datas": base64.b64encode(pdf_content),
                "res_model": "hr.version",
                "res_id": self.id,
                "mimetype": "application/pdf",
            }
        )

        mail_template = self.env.ref("sv_hr_contract.email_template_work_contract")
        mail_template.attachment_ids = [(6, 0, [attachment.id])]
        mail_template.send_mail(
            self.id,
            force_send=True,
            email_values={
                "email_to": self.employee_id.work_email
                if self.employee_id.work_email
                else UserError(_("The email doesn't exist")),
                "author_id": self.env.user.partner_id.id
                if self.env.user.partner_id
                else UserError(_("Sender not found")),
            },
        )
        message = _("Email sent successfully to %s", self.employee_id.name)
        return self.message_post(body=message, attachment_ids=[attachment.id])

    def _compute_name(self):
        if self.employee_id:
            employee_code = self.employee_id.employee_code
            name = f"{employee_code}/HĐLĐ - SV"
        else:
            name = ""
        return name

    def update_contract_code_after_change_logic(self):
        for rec in self:
            contract_type_id = rec.get("contract_type_id")
            contract_type = (
                self.env["hr.contract.type"].browse(contract_type_id)
                if contract_type_id
                else False
            )

            suffix = ""
            if contract_type and contract_type.code_contract_type == "official":
                suffix = "HĐLĐ - SV"
            elif contract_type and contract_type.code_contract_type == "trial":
                suffix = "HĐTN - SV"

            employee_id = self.env["hr.employee"].browse(rec.get("employee_id"))
            employee_code = (
                employee_id.employee_code
                if employee_id and employee_id.employee_code
                else None
            )

            rec.write(
                {"name": f"{employee_code}/{suffix}" if employee_code else suffix}
            )

    def write(self, vals):
        res = super().write(vals)
        if "employee_id" in vals:
            for rec in self:
                rec.name = rec._compute_name()
        return res

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft"):
                raise ValidationError('Chỉ được xóa bản ghi ở trạng thái "Nháp"!')
        return super().unlink()

    @api.depends("department_id", "job_position_id")
    def _compute_allowance(self):
        for rec in self:
            rec.allowance_line_ids = self.env["hr.allowance.line"].search(
                [
                    ("department_id", "=", rec.department_id.id),
                    ("job_position_id", "=", rec.job_position_id.id),
                ]
            )

    @api.model
    def get_contract_infor(self):
        data = {}
        today = date.today()
        employee = (
            self.env["hr.employee"]
            .sudo()
            .search([("user_id", "=", self._uid)], limit=1)
        )
        if employee:
            contract = (
                self.env["hr.version"]
                .sudo()
                .search(
                    [
                        ("employee_id", "=", employee.id),
                        ("active", "=", True),
                        ("contract_date_start", "<=", today),
                        "|",
                        ("contract_date_end", "=", False),
                        ("contract_date_end", ">=", today),
                    ],
                    limit=1,
                    order="contract_date_start desc",
                )
            )
            field_info = contract.fields_get(["time_contract"])["time_contract"]
            selection_dict = dict(field_info["selection"])
            label_time_contract = selection_dict.get(contract.time_contract, "")
            if contract:
                data = {
                    "contract_id": contract.id,
                    "contract_name": contract.name if contract.name else "",
                    "contract_type_id": contract.contract_type_id.id
                    if contract.contract_type_id
                    else "",
                    "contract_type_name": contract.contract_type_id.name
                    if contract.contract_type_id
                    else "",
                    "date_start": contract.date_start,
                    "time_contract": label_time_contract,
                    "date_end": contract.date_end,
                    # 'wage_type': contract.wage_type,
                    # 'schedule_pay': contract.schedule_pay,
                    "wage": contract.wage,
                    "performance_salary": contract.performance_salary,
                    "shift_meal_allowance": contract.shift_meal_allowance,
                    "fuel_allowance": contract.fuel_allowance,
                    "phone_allowance": contract.phone_allowance,
                    "travel_allowance": contract.travel_allowance,
                    "performance_bonus": contract.performance_bonus,
                    "negotiable_income": contract.negotiable_income,
                    "computer_allowance": contract.computer_allowance,
                    "tools_allowance": contract.tools_allowance,
                    "concurrent_allowance": contract.concurrent_allowance,
                    "special_allowance": contract.special_allowance,
                    "cashier_allowance": contract.cashier_allowance,
                    "overtime_allowance": contract.overtime_allowance,
                    "accommodation_allowance": contract.accommodation_allowance,
                    "road_allowance": contract.road_allowance,
                    "night_shift_allowance": contract.night_shift_allowance,
                    "other_one_allowance": contract.other_one_allowance,
                    "other_two_allowance": contract.other_two_allowance,
                    "other_three_allowance": contract.other_three_allowance,
                    "total_salary": contract.total_salary,
                }
        return data
