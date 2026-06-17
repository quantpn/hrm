from odoo import fields, models, api
from datetime import datetime, date, timedelta
from calendar import monthrange
from collections import defaultdict
from odoo.exceptions import ValidationError, UserError


class ShiftAssignmentSheet(models.Model):
    _name = "shift.assignment.sheet"
    _description = "Bảng phân ca nhân viên"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "year desc, month desc, id desc"

    name = fields.Char(string="Tên bảng", compute="compute_name", store=True)
    month = fields.Selection(
        [(str(i), f"Tháng {i}") for i in range(1, 13)],
        string="Tháng",
        required=True,
        tracking=True,
    )
    year = fields.Integer(
        string="Năm",
        required=True,
        default=lambda self: datetime.now().year,
        tracking=True,
    )
    group_id = fields.Many2one(
        "sv.employee.group", string="Chi nhánh", required=True, tracking=True
    )
    line_ids = fields.One2many(
        "shift.assignment.line", "sheet_id", string="Chi tiết phân ca", tracking=True
    )
    days_in_month = fields.Integer(
        string="Số ngày trong tháng",
        compute="_compute_days_in_month",
        store=True,
        readonly=False,
        tracking=True,
    )
    total_work = fields.Float(
        "Tổng công thực tế", compute="_compute_total_work", store=False, readonly=True
    )
    work_month = fields.Float(
        "Tổng công định biên tháng", compute="_compute_work_month", store=False
    )
    work_current = fields.Float(
        string="Tổng công định biên (hiện tại)",
        compute="_compute_work_current",
        store=False,
    )
    percentage_month = fields.Float(
        string="Quỹ công sử dụng (Tháng)",
        compute="_compute_percentages",
        store=False,
    )
    percentage_current = fields.Float(
        string="Quỹ công sử dụng (Hiện tại)",
        compute="_compute_percentages",
        store=False,
    )
    not_edit = fields.Boolean("Không sửa chi nhánh", default=False)

    _sql_constraints = [
        (
            "unique_month_year_group",
            "unique(month, year, group_id)",
            "Đã tồn tại bảng phân ca cho chi nhánh này trong tháng/năm đã chọn.",
        )
    ]

    def action_open_lines(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Chi tiết phân ca",
            "res_model": "shift.assignment.line",
            "view_mode": "list",
            "domain": [("sheet_id", "=", self.id)],
            "context": {
                "default_sheet_id": self.id,
                "assign_month": self.month,
                "assign_year": self.year,
            },
            "target": "current",
        }

    def _compute_total_work(self):
        # today = datetime.today().day
        for rec in self:
            total = 0.0
            for line in rec.line_ids:
                if line.job_id.no_staffing:
                    continue
                for i in range(1, 32):
                    resource_calendar = getattr(line, f"day_{i}", False)
                    if resource_calendar and resource_calendar.number_work:
                        total += resource_calendar.number_work
            rec.total_work = total

    def _compute_work_current(self):
        today = datetime.today()
        current_day = today.day
        current_month = today.month
        current_year = today.year
        for rec in self:
            sheet_month = int(rec.month)
            sheet_year = rec.year
            total = rec.work_month or 0.0
            if (sheet_year < current_year) or (
                sheet_year == current_year and sheet_month < current_month
            ):
                rec.work_current = total
                continue

            if current_day <= 7:
                rec.work_current = total * 1 / 4
            elif 8 <= current_day <= 15:
                rec.work_current = total * 2 / 4
            elif 16 <= current_day <= 23:
                rec.work_current = total * 3 / 4
            else:
                rec.work_current = total

    def _compute_percentages(self):
        for rec in self:
            rec.percentage_month = 0.0
            rec.percentage_current = 0.0
            if rec.work_month:
                rec.percentage_month = rec.total_work / rec.work_month
            if rec.work_current:
                rec.percentage_current = rec.total_work / rec.work_current

    # @api.depends('month', 'year', 'group_id')
    def _compute_work_month(self):
        for rec in self:
            work_month = 0.0
            if not rec.month or not rec.year or not rec.group_id:
                rec.work_month = 0.0
                continue
            year = rec.year
            month = int(rec.month)
            first_day = date(year, month, 1)
            last_day = date(year, month, monthrange(year, month)[1])
            days_in_month = days_in_month = (last_day - first_day).days + 1
            staffing_plan_line = self.env["staffing.plan.line"].search(
                [
                    ("group_id", "=", rec.group_id.id),
                    ("plan_id.state", "=", "approved"),
                    ("plan_id.start_date", "<=", last_day),
                    ("plan_id.end_date", ">=", first_day),
                ],
                limit=1,
            )
            if staffing_plan_line:
                manager_count = staffing_plan_line.approve_manager or 0
                assistant_count = staffing_plan_line.approve_assistant or 0
                total_manager_assistant = manager_count + assistant_count

                sale = staffing_plan_line.approve_sale or 0
                cashier = staffing_plan_line.approve_cashier or 0
                total_staff = sale + cashier
                work_month = (days_in_month - 4) * total_manager_assistant + (
                    days_in_month - 2
                ) * total_staff
            rec.work_month = work_month

    @api.depends("group_id")
    def compute_name(self):
        for rec in self:
            name = "BẢNG PHÂN CA"
            if rec.group_id:
                name += f"_{rec.group_id.name}"
            rec.name = name

    @api.model
    def get_daily_shift_counts(self, sheet_id):
        """
        Called via RPC from JS to get shift counts for all days.
        Sử dụng trường is_morning_shift, is_full_shift và is_afternoon_shift trên resource.calendar
        """
        sheet = self.browse(sheet_id)
        sheet.ensure_one()
        if not sheet.month or not sheet.year or not sheet.days_in_month:
            return {"morning": {}, "afternoon": {}}
        days_in_month = sheet.days_in_month
        morning_counts = defaultdict(int)
        afternoon_counts = defaultdict(int)
        full_counts = defaultdict(int)

        all_shift_fields = [f"day_{i}" for i in range(1, days_in_month + 1)]
        shift_ids_to_fetch = []

        for line in sheet.line_ids:
            for day_field in all_shift_fields:
                shift = getattr(line, day_field, False)
                if shift:
                    shift_ids_to_fetch.append(shift.id)

        # Loại bỏ các ID trùng lặp và fetch data của chúng
        unique_shift_ids = list(set(shift_ids_to_fetch))
        if not unique_shift_ids:
            return {"morning": {}, "afternoon": {}}

        # Đọc trực tiếp 2 trường boolean từ các shift
        shifts_data = self.env["resource.calendar"].search_read(
            domain=[("id", "in", unique_shift_ids)],
            fields=["is_morning_shift", "is_afternoon_shift", "is_full_shift"],
        )

        # Chuyển đổi list of dicts thành dict {id: {data}} để tra cứu nhanh
        shifts_map = {data["id"]: data for data in shifts_data}

        # 2. Lặp qua các dòng và các ngày để đếm
        for i in range(1, days_in_month + 1):
            day_field = f"day_{i}"
            for line in sheet.line_ids:
                shift = getattr(line, day_field, False)

                if shift and shift.id in shifts_map:
                    shift_data = shifts_map[shift.id]

                    # Đếm dựa trên trường Ca sáng mới
                    if shift_data.get("is_morning_shift"):
                        morning_counts[day_field] += 1

                    # Đếm dựa trên trường Ca chiều mới
                    if shift_data.get("is_afternoon_shift"):
                        afternoon_counts[day_field] += 1

                    # Đếm dựa trên trường Ca full mới
                    if shift_data.get("is_full_shift"):
                        full_counts[day_field] += 1
        # Chuyển defaultdict thành dict thường để trả về
        return {
            "morning": dict(morning_counts),
            "afternoon": dict(afternoon_counts),
            "full": dict(full_counts),
        }

    def copy(self, default=None):
        default = dict(default or {})
        default.update(
            {
                "group_id": False,
                "name": f"{self.name or 'Bảng phân ca'} (Nhân bản)",
            }
        )

        new_lines = []
        for line in self.line_ids:
            new_line_vals = line.copy_data()[0]
            new_line_vals.update(
                {
                    "sheet_id": None,
                }
            )
            new_lines.append((0, 0, new_line_vals))

        default["line_ids"] = new_lines

        return super().copy(default)

    @api.constrains("month", "year", "group_id")
    def _check_month_year_group(self):
        for sheet in self:
            domain = [
                ("month", "=", sheet.month),
                ("year", "=", sheet.year),
                ("group_id", "=", sheet.group_id.id),
                ("id", "!=", sheet.id),  # tránh chính nó
            ]
            if self.search_count(domain):
                raise ValidationError(
                    f"Đã tồn tại bảng phân ca cho Chi nhánh '{sheet.group_id.name}' tháng {sheet.month}/{sheet.year}!"
                )

    # @api.constrains('month', 'year')
    # def _check_month_year_not_in_past(self):
    #     today = date.today()
    #     current_month = today.month
    #     current_year = today.year
    #
    #     for record in self:
    #         try:
    #             month = int(record.month)
    #         except (ValueError, TypeError):
    #             continue
    #         year = record.year
    #         if (year < current_year) or (year == current_year and month < current_month):
    #             raise ValidationError("Không thể chọn tháng/năm trong quá khứ.")

    @api.depends("month", "year")
    def _compute_days_in_month(self):
        for rec in self:
            if rec.month and rec.year:
                try:
                    month_int = int(rec.month)
                    rec.days_in_month = monthrange(rec.year, month_int)[1]
                except Exception:
                    rec.days_in_month = 0
            else:
                rec.days_in_month = 0

    def recompute_employees(self):
        if not self.group_id or not self.month or not self.year:
            return

        employees = self.env["hr.employee"].search(
            [("group_id", "=", self.group_id.id), ("work_status", "=", "working")]
        )
        if not employees:
            return

        existing_emp_ids = set(self.line_ids.mapped("employee_id").ids)

        sorted_employees = sorted(
            [emp for emp in employees if emp.id not in existing_emp_ids],
            key=lambda e: (
                int(e.level_id.code[1:])
                if e.level_id and e.level_id.code and e.level_id.code[1:].isdigit()
                else 999,
                e.job_id.sequence if e.job_id else 999,
                e.name or "",
            ),
        )
        self.line_ids = [(0, 0, {"employee_id": emp.id}) for emp in sorted_employees]

    def recompute_plan(self):
        self._compute_days_in_month()
        self._compute_total_work()
        self._compute_work_current()
        self._compute_work_month()
        self._compute_percentages()

    @api.onchange("group_id")
    def _onchange_group_id(self):
        self.recompute_employees()

    @api.constrains("group_id")
    def _check_group_id_not_changed(self):
        for rec in self:
            if not rec._origin or not rec._origin.id:
                continue
            if rec.group_id != rec._origin.group_id:
                raise ValidationError(
                    "Không được phép sửa chi nhánh sau khi đã tạo bảng phân ca."
                )

    def unlink(self):
        today = fields.Date.today()
        for rec in self:
            if not self.env.user.has_group("base.group_system") and (
                int(rec.year) < today.year
                or (int(rec.year) == today.year and int(rec.month) <= today.month)
            ):
                raise ValidationError("Chỉ được phép xóa bảng phân ca ở tương lai.")
        return super().unlink()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["not_edit"] = True
        return super().create(vals_list)

    def write(self, vals):
        for sheet in self:
            if sheet.line_ids:
                # Nếu có line_ids thì không cho đổi month hoặc year
                if "month" in vals or "year" in vals:
                    raise UserError(
                        "Không thể thay đổi Tháng/Năm khi bảng đã có dữ liệu phân ca."
                    )
        return super().write(vals)


class ShiftAssignmentLine(models.Model):
    _name = "shift.assignment.line"
    _description = "Chi tiết phân ca theo nhân viên"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    sheet_id = fields.Many2one(
        "shift.assignment.sheet",
        string="Bảng phân ca",
        required=True,
        ondelete="cascade",
    )
    employee_id = fields.Many2one(
        "hr.employee", string="Nhân viên", required=True, tracking=True
    )
    employee_code = fields.Char(
        related="employee_id.employee_code", string="Mã nhân viên"
    )
    job_id = fields.Many2one("hr.job", related="employee_id.job_id", string="Chức danh")
    off_days = fields.Float(
        "Số ngày OFF", compute="_compute_number_work", store=True, readonly=True
    )
    number_work = fields.Float(
        "Tổng công",
        help="Tổng công của mỗi nhân viên trong tháng",
        compute="_compute_number_work",
        store=True,
        readonly=True,
    )
    month = fields.Selection(related="sheet_id.month", string="Tháng", store=True)
    year = fields.Integer(related="sheet_id.year", string="Năm", store=True)

    day_1 = fields.Many2one("resource.calendar", string="Ngày 1", tracking=True)
    day_2 = fields.Many2one("resource.calendar", string="Ngày 2", tracking=True)
    day_3 = fields.Many2one("resource.calendar", string="Ngày 3", tracking=True)
    day_4 = fields.Many2one("resource.calendar", string="Ngày 4", tracking=True)
    day_5 = fields.Many2one("resource.calendar", string="Ngày 5", tracking=True)
    day_6 = fields.Many2one("resource.calendar", string="Ngày 6", tracking=True)
    day_7 = fields.Many2one("resource.calendar", string="Ngày 7", tracking=True)
    day_8 = fields.Many2one("resource.calendar", string="Ngày 8", tracking=True)
    day_9 = fields.Many2one("resource.calendar", string="Ngày 9", tracking=True)
    day_10 = fields.Many2one("resource.calendar", string="Ngày 10", tracking=True)
    day_11 = fields.Many2one("resource.calendar", string="Ngày 11", tracking=True)
    day_12 = fields.Many2one("resource.calendar", string="Ngày 12", tracking=True)
    day_13 = fields.Many2one("resource.calendar", string="Ngày 13", tracking=True)
    day_14 = fields.Many2one("resource.calendar", string="Ngày 14", tracking=True)
    day_15 = fields.Many2one("resource.calendar", string="Ngày 15", tracking=True)
    day_16 = fields.Many2one("resource.calendar", string="Ngày 16", tracking=True)
    day_17 = fields.Many2one("resource.calendar", string="Ngày 17", tracking=True)
    day_18 = fields.Many2one("resource.calendar", string="Ngày 18", tracking=True)
    day_19 = fields.Many2one("resource.calendar", string="Ngày 19", tracking=True)
    day_20 = fields.Many2one("resource.calendar", string="Ngày 20", tracking=True)
    day_21 = fields.Many2one("resource.calendar", string="Ngày 21", tracking=True)
    day_22 = fields.Many2one("resource.calendar", string="Ngày 22", tracking=True)
    day_23 = fields.Many2one("resource.calendar", string="Ngày 23", tracking=True)
    day_24 = fields.Many2one("resource.calendar", string="Ngày 24", tracking=True)
    day_25 = fields.Many2one("resource.calendar", string="Ngày 25", tracking=True)
    day_26 = fields.Many2one("resource.calendar", string="Ngày 26", tracking=True)
    day_27 = fields.Many2one("resource.calendar", string="Ngày 27", tracking=True)
    day_28 = fields.Many2one("resource.calendar", string="Ngày 28", tracking=True)
    day_29 = fields.Many2one("resource.calendar", string="Ngày 29", tracking=True)
    day_30 = fields.Many2one("resource.calendar", string="Ngày 30", tracking=True)
    day_31 = fields.Many2one("resource.calendar", string="Ngày 31", tracking=True)

    _sql_constraints = [
        (
            "unique_sheet_employee",
            "unique(sheet_id, employee_id)",
            "Nhân viên đã được phân ca trong bảng này.",
        )
    ]

    @api.depends(
        "day_1",
        "day_2",
        "day_3",
        "day_4",
        "day_5",
        "day_6",
        "day_7",
        "day_8",
        "day_9",
        "day_10",
        "day_11",
        "day_12",
        "day_13",
        "day_14",
        "day_15",
        "day_16",
        "day_17",
        "day_18",
        "day_19",
        "day_20",
        "day_21",
        "day_22",
        "day_23",
        "day_24",
        "day_25",
        "day_26",
        "day_27",
        "day_28",
        "day_29",
        "day_30",
        "day_31",
    )
    def _compute_number_work(self):
        for record in self:
            total = 0.0
            off_days = 0.0
            for i in range(1, 32):  # từ 1 đến 31
                day_field_name = f"day_{i}"
                day_calendar = getattr(record, day_field_name)
                if day_calendar and day_calendar.number_work:
                    total += day_calendar.number_work
                if day_calendar.name and day_calendar.name.strip().lower() == "off":
                    off_days += 1
            record.number_work = total
            record.off_days = off_days

    @api.model
    def get_off_days(self, employee_ids, month, year):
        month = int(month)
        year = int(year)

        start_date = date(year, month, 1)
        end_date = (
            date(year + 1, 1, 1) - timedelta(days=1)
            if month == 12
            else date(year, month + 1, 1) - timedelta(days=1)
        )

        leaves = self.env["hr.leave"].search(
            [
                ("employee_id", "in", employee_ids),
                ("state", "=", "validate"),
                ("request_date_from", "<=", end_date),
                ("request_date_to", ">=", start_date),
            ]
        )

        leaves_by_employee = defaultdict(list)
        for leave in leaves:
            leaves_by_employee[leave.employee_id.id].append(leave)

        result = {}
        for emp_id in employee_ids:
            emp_leaves = leaves_by_employee.get(emp_id, [])
            total = sum(leave.number_of_days for leave in emp_leaves)
            result[emp_id] = total

        return result

    def write(self, vals):
        if self.env.user.has_group("base.group_system"):
            return super().write(vals)

        today = fields.Date.today()
        allowed_start = today - timedelta(days=4)
        for rec in self:
            for field_name, new_val in vals.items():
                if field_name.startswith("day_"):
                    # Xác định ngày thực tế của field day_X
                    day_num = int(field_name.split("_")[1])
                    rec_date = date(int(rec.year), int(rec.month), day_num)

                    # Nếu ngày đó nằm ngoài khoảng cho phép thì chặn
                    if not allowed_start <= rec_date:
                        old_val = rec[field_name].id if rec[field_name] else False
                        new_val_id = (
                            new_val.id if hasattr(new_val, "id") else new_val or False
                        )
                        if old_val != new_val_id:
                            raise ValidationError(
                                f"KHÔNG ĐƯỢC SỬA DỮ LIỆU NGÀY {rec_date.strftime('%d/%m/%Y')} (chỉ cho phép sửa trong 5 ngày gần nhất)."
                            )
        return super().write(vals)

    def action_show_history(self):
        self.ensure_one()
        return {
            "name": f"Chi tiết phân ca: {self.employee_id.name}",
            "type": "ir.actions.act_window",
            "res_model": "shift.assignment.line",
            "res_id": self.id,
            "view_mode": "form",
            "view_id": self.env.ref("sv_hr_custom.view_shift_assignment_line_form").id,
            "target": "current",
        }
