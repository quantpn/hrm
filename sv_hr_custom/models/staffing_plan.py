from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import xlrd
import openpyxl
from functools import partial


class StaffingPlan(models.Model):
    _name = "staffing.plan"
    _description = "Định biên nhân sự"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    name = fields.Char("Tên định biên", copy=False)
    start_date = fields.Date("Ngày bắt đầu")
    end_date = fields.Date("Ngày kết thúc")
    content = fields.Char("Nội dung")
    note = fields.Text("Ghi chú")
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
        tracking=True,
    )
    create_user_id = fields.Many2one(
        "res.users", "Người đề xuất", default=lambda self: self.env.user
    )
    line_ids = fields.One2many("staffing.plan.line", "plan_id", "Định biên")
    staffing_plan_business_file = fields.Binary(
        "Định biên khối kinh doanh Khối kinh doanh"
    )
    name_file_plan_business = fields.Char("Tên file định biên Khối kinh doanh")
    staffing_plan_office_file = fields.Binary(
        "Định biên khối kinh doanh Khối văn phòng"
    )
    name_file_plan_office = fields.Char("Tên file định biên Khối văn phòng")
    business_file = fields.Many2many(
        "ir.attachment",
        "att_business_file_rel",
        "business_file_id",
        "attachment_id",
        "File Định biên Khối kinh doanh",
    )
    office_file = fields.Many2many(
        "ir.attachment",
        "att_office_file_rel",
        "office_file_id",
        "attachment_id",
        "File Định biên Khối văn phòng",
    )
    active = fields.Boolean("Hoạt động", default=True)
    filtered_line_ids = fields.One2many(
        "staffing.plan.line",
        "plan_id",
        string="Báo cáo định biên",
        compute="_compute_filtered_line_ids",
        store=False,
    )
    x_approval_progress_ids = fields.One2many(
        "approval.progress", "plan_id", "Tiến trình phê duyệt", copy=False
    )
    x_current_approver_ids = fields.Many2many(
        "res.users",
        "current_approver_sp_rel",
        string="Bước phê duyệt",
        store=True,
        copy=False,
    )
    show_report = fields.Boolean("Hiển thị báo cáo định biên", default=False)
    line_office_ids = fields.One2many(
        "staffing.plan.line.office",
        "plan_id",
        "Định biên khối VP",
    )
    line_office_detail_ids = fields.One2many(
        "staffing.plan.line.office",
        "plan_id",
        "Định biên khối VP chi tiết",
        compute="_compute_filtered_line_office",
        inverse="_inverse_line_office_detail",
        store=False,
    )
    line_office_summary_ids = fields.One2many(
        "staffing.plan.line.office",
        "plan_id",
        string="Định biên khối VP Tổng quát",
        compute="_compute_filtered_line_office",
        inverse="_inverse_line_office_detail",
        store=False,
    )
    type = fields.Selection(
        [("business", "Kinh doanh"), ("office", "Văn phòng")],
        default="business",
        string="Loại định biên",
    )
    reject_reason = fields.Char(
        string="Lý do từ chối",
    )

    _sql_constraints = [
        (
            "name_uniq",
            "unique (name)",
            "Tên kế hoạch đã tồn tại. Vui lòng chọn tên khác.",
        ),
    ]

    def _inverse_line_office_detail(self):
        pass

    @api.depends("line_office_ids.line_summary")
    def _compute_filtered_line_office(self):
        for rec in self:
            rec.line_office_detail_ids = rec.line_office_ids.filtered(
                lambda l: not l.line_summary
            )
            rec.line_office_summary_ids = rec.line_office_ids.filtered(
                lambda l: l.line_summary
            )

    @api.depends("line_ids.group_id")
    def _compute_filtered_line_ids(self):
        for rec in self:
            rec.filtered_line_ids = rec.line_ids.filtered(lambda r: not r.group_id)

    @api.constrains("start_date", "end_date")
    def check_constrains_date(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.start_date > rec.end_date:
                raise ValidationError(
                    "Thời gian bắt đầu phải bé hơn thời gian kết thúc!"
                )

            # overlapping = self.search([
            #     ('id', '!=', rec.id),
            #     ('state', '!=', 'cancel'),
            #     '|',
            #     '&',
            #     ('start_date', '<', rec.start_date),
            #     ('end_date', '>', rec.start_date),
            #     '&',
            #     ('start_date', '<', rec.end_date),
            #     ('end_date', '>', rec.end_date),
            # ], limit=1)
            #
            # if overlapping:
            #     raise ValidationError(
            #         "Khoảng thời gian của phiếu này giao với phiếu khác (%s) đang không ở trạng thái 'Hủy'." % overlapping.name
            #     )

    def cancel(self):
        self.write({"state": "cancel"})

    def draft(self):
        self.write({"state": "draft"})

    def _load_xlsx(self, file_io):
        workbook = openpyxl.load_workbook(file_io, data_only=True)
        sheet = workbook.active
        self.name_file_plan_business = workbook.sheetnames[0]

        for idx, row in enumerate(sheet.iter_rows(min_row=2), start=2):
            self._create_plan_line(row, idx, lambda cell: cell.value)

    def _load_xls(self, data):
        workbook = xlrd.open_workbook(file_contents=data)
        sheet = workbook.sheet_by_index(0)
        self.name_file_plan_business = sheet.name

        for idx in range(1, sheet.nrows):  # Dòng 2 trong Excel là dòng chỉ số 1
            row = sheet.row(idx)
            self._create_plan_line(
                row,
                idx + 1,
                lambda cell: cell.value if hasattr(cell, "value") else cell,
            )

    def _create_plan_line(self, row, idx, get_value):
        try:
            sequence = get_value(row[0])
            department_name = get_value(row[1])
            group_code = get_value(row[2])
            approve_director = get_value(row[3]) or 0
            approve_manager = get_value(row[4]) or 0
            approve_assistant = get_value(row[5]) or 0
            approve_sale = get_value(row[6]) or 0
            approve_cashier = get_value(row[7]) or 0
            approve_receptionist = get_value(row[8]) or 0
            current_director = get_value(row[9]) or 0
            current_manager = get_value(row[10]) or 0
            current_assistant = get_value(row[11]) or 0
            current_sale = get_value(row[12]) or 0
            current_cashier = get_value(row[13]) or 0
            current_receptionist = get_value(row[14]) or 0
            boundary_director = get_value(row[15]) or 0
            boundary_manager = get_value(row[16]) or 0
            boundary_assistant = get_value(row[17]) or 0
            boundary_sale = get_value(row[18]) or 0
            boundary_cashier = get_value(row[19]) or 0
            boundary_receptionist = get_value(row[20]) or 0
            note = get_value(row[21]) or ""

            group = self.env["sv.employee.group"].search(
                [("group_code", "=", group_code)], limit=1
            )
            department = self.env["hr.department"].search(
                [("name", "=", department_name)], limit=1
            )

            if not group:
                raise ValueError(
                    f"Không tìm thấy chi nhánh có mã {group_code} tại dòng {idx}"
                )
            if not department:
                raise ValueError(
                    f"Không tìm thấy khu vực {department_name} tại dòng {idx}"
                )

            self.line_ids += [
                (
                    0,
                    0,
                    {
                        "sequence": sequence,
                        "department_id": department.id,
                        "group_id": group.id,
                        "approve_director": approve_director,
                        "approve_manager": approve_manager,
                        "approve_assistant": approve_assistant,
                        "approve_cashier": approve_cashier,
                        "approve_receptionist": approve_receptionist,
                        "approve_sale": approve_sale,
                        "current_director": current_director,
                        "current_manager": current_manager,
                        "current_assistant": current_assistant,
                        "current_sale": current_sale,
                        "current_cashier": current_cashier,
                        "current_receptionist": current_receptionist,
                        "boundary_director": boundary_director,
                        "boundary_manager": boundary_manager,
                        "boundary_assistant": boundary_assistant,
                        "boundary_sale": boundary_sale,
                        "boundary_cashier": boundary_cashier,
                        "boundary_receptionist": boundary_receptionist,
                        "note": note,
                    },
                )
            ]
        except IndexError as exc:
            raise ValueError(f"Sai định dạng cột tại dòng {idx}") from exc

    def action_open_import_wizard(self):
        return {
            "name": "Import Doanh số cửa hàng",
            "type": "ir.actions.act_window",
            "res_model": "store.sales.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"active_id": self.id},
        }

    def action_open_import_personal_sales_wizard(self):
        return {
            "name": "Import Doanh số cá nhân",
            "type": "ir.actions.act_window",
            "res_model": "personal.sales.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"active_id": self.id},
        }

    def write(self, vals):
        if "state" in vals and vals["state"] == "approved":
            self.set_approved()
            for plan in self:
                if plan.type == "business":
                    plan._check_branch_duplication(plan)

        return super().write(vals)

    def set_approved(self):
        self.ensure_one()
        if self.type == "office":
            # cập nhật số lượng định biên cho chức danh
            for line in self.line_office_ids:
                line.job_id.planned_headcount = line.approve_total

    def _check_branch_duplication(self, plan):
        """Kiểm tra chi nhánh trùng trong cùng phiếu và giữa các phiếu khác."""
        seen = {}
        for line in plan.line_ids:
            branch = line.group_id
            if not branch:
                continue
            if branch.id in seen:
                raise ValidationError(
                    _("Chi nhánh '%s' bị trùng lặp trong danh sách dòng chi tiết!")
                    % (branch.name, seen[branch.id].display_name, line.display_name)
                )
            seen[branch.id] = line

        overlapping_plans = self.search(
            [
                ("id", "!=", plan.id),
                ("type", "=", "business"),
                ("state", "=", "approved"),
                ("start_date", "<=", plan.end_date),
                ("end_date", ">=", plan.start_date),
            ]
        )
        if overlapping_plans:
            branch_ids = set(plan.line_ids.mapped("group_id.id"))
            for other_plan in overlapping_plans:
                other_branch_ids = set(other_plan.line_ids.mapped("group_id.id"))
                duplicate_ids = branch_ids & other_branch_ids

                if duplicate_ids:
                    filter_func = partial(
                        lambda l, dup_ids: l.group_id.id in dup_ids,
                        dup_ids=duplicate_ids,
                    )
                    duplicate_lines = other_plan.line_ids.filtered(filter_func)
                    duplicate_names = ", ".join(duplicate_lines.mapped("group_id.name"))
                    # duplicate_names = ', '.join(
                    #     other_plan.line_ids
                    #     .filtered(lambda l: l.group_id.id in duplicate_ids)
                    #     .mapped('group_id.name')
                    # )

                    raise ValidationError(
                        _(
                            "Không thể phê duyệt phiếu định biên này.\nCác chi nhánh sau đã có trong phiếu định biên '%s' (hiệu lực từ %s đến %s): %s"
                        )
                        % (
                            other_plan.display_name,
                            other_plan.start_date.strftime("%d/%m/%Y"),
                            other_plan.end_date.strftime("%d/%m/%Y"),
                            duplicate_names,
                        )
                    )

    def recompute_plan(self):
        if self.type == "business":
            if not self.line_ids:
                raise ValidationError("Không có dữ liệu để tính toán lại định biên!")

            DIRECTOR_CODES = (
                "GDKV_I",
                "GDKV_II",
                "GDKV_III",
                "GDKV_IV",
                "GDKV_V",
                "GDKV_VI",
            )
            MANAGER_CODES = ("QLCN",)
            ASSISTANT_CODES = ("CD_151",)
            SALE_CODES = ("CV60",)
            CASHIER_CODES = ("CV61",)
            RECEPTION_CODES = ("NV42",)

            for line in self.line_ids:
                if not line.department_id or not line.group_id:
                    continue
                employees = self.env["hr.employee"].search(
                    [
                        ("work_status", "=", "working"),
                        ("group_id", "=", line.group_id.id),
                        ("department_id", "=", line.department_id.id),
                    ]
                )

                # Tính số lượng theo chức danh
                current_director = len(
                    employees.filtered(
                        lambda e: e.job_id.position_code in DIRECTOR_CODES
                    )
                )
                current_manager = len(
                    employees.filtered(
                        lambda e: e.job_id.position_code in MANAGER_CODES
                    )
                )
                current_assistant = len(
                    employees.filtered(
                        lambda e: e.job_id.position_code in ASSISTANT_CODES
                    )
                )
                current_sale = len(
                    employees.filtered(lambda e: e.job_id.position_code in SALE_CODES)
                )
                current_cashier = len(
                    employees.filtered(
                        lambda e: e.job_id.position_code in CASHIER_CODES
                    )
                )
                current_receptionist = len(
                    employees.filtered(
                        lambda e: e.job_id.position_code in RECEPTION_CODES
                    )
                )
                current_total = (
                    current_director
                    + current_manager
                    + current_assistant
                    + current_sale
                    + current_cashier
                    + current_receptionist
                )

                # cập nhật line
                line.write(
                    {
                        "current_director": current_director,
                        "current_manager": current_manager,
                        "current_assistant": current_assistant,
                        "current_sale": current_sale,
                        "current_cashier": current_cashier,
                        "current_receptionist": current_receptionist,
                        "current_total": current_total,
                        "boundary_director": current_director - line.approve_director,
                        "boundary_manager": current_manager - line.approve_manager,
                        "boundary_assistant": current_assistant
                        - line.approve_assistant,
                        "boundary_sale": current_sale - line.approve_sale,
                        "boundary_cashier": current_cashier - line.approve_cashier,
                        "boundary_receptionist": current_receptionist
                        - line.approve_receptionist,
                        "number_staff": current_total - line.approve_total,
                        "usage_rate": current_total / line.approve_total
                        if line.approve_total
                        else 0,
                    }
                )
        else:
            # --- Xử lý định biên khối văn phòng ---
            for office in self.line_office_ids:
                domain = [("work_status", "=", "working")]
                if office.division_id:
                    domain.append(("division_id", "=", office.division_id.id))
                if office.department_id:
                    domain.append(("department_id", "=", office.department_id.id))
                if office.group_id:
                    domain.append(("group_id", "=", office.group_id.id))
                if office.job_id:
                    domain.append(("job_id", "=", office.job_id.id))

                employees = self.env["hr.employee"].search(domain)

                current_hn = len(
                    employees.filtered(
                        lambda e: (
                            e.area_category_id and e.area_category_id.code == "VPHN"
                        )
                    )
                )
                current_th = len(
                    employees.filtered(
                        lambda e: (
                            e.area_category_id and e.area_category_id.code == "VPTH"
                        )
                    )
                )
                current_total = current_hn + current_th

                office.write(
                    {
                        "current_hn": current_hn,
                        "current_th": current_th,
                        "current_total": current_total,
                        "boundary_hn": current_hn - office.approve_hn,
                        "boundary_th": current_th - office.approve_th,
                        "boundary_total": current_total - office.approve_total,
                        "usage_hn": round(current_hn / office.approve_hn, 2)
                        if office.approve_hn
                        else 0,
                        "usage_th": round(current_th / office.approve_th, 2)
                        if office.approve_th
                        else 0,
                        "usage_rate": round(current_total / office.approve_total, 2)
                        if office.approve_total
                        else 0,
                    }
                )

            self.line_office_ids.filtered(lambda l: l.line_summary).unlink()
            # Nhóm dữ liệu chi tiết (line_summary=False) theo department
            summary_data = {}
            for line in self.line_office_ids.filtered(lambda l: not l.line_summary):
                dept = line.department_id.id
                if not dept:
                    continue
                if dept not in summary_data:
                    summary_data[dept] = {
                        "department_id": line.department_id.id,
                        "approve_total": 0,
                        "approve_hn": 0,
                        "approve_th": 0,
                        "current_total": 0,
                        "current_hn": 0,
                        "current_th": 0,
                        "boundary_total": 0,
                        "boundary_hn": 0,
                        "boundary_th": 0,
                        "note": "",
                    }
                d = summary_data[dept]
                d["approve_total"] += line.approve_total
                d["approve_hn"] += line.approve_hn
                d["approve_th"] += line.approve_th
                d["current_total"] += line.current_total
                d["current_hn"] += line.current_hn
                d["current_th"] += line.current_th
                d["boundary_total"] += line.boundary_total
                d["boundary_hn"] += line.boundary_hn
                d["boundary_th"] += line.boundary_th

            # Tạo các dòng tổng hợp mới
            new_lines = []
            for dept_data in summary_data.values():
                approve_total = dept_data["approve_total"]
                current_total = dept_data["current_total"]
                usage_rate = (
                    round(current_total / approve_total, 2) if approve_total else 0
                )
                usage_hn = (
                    round(dept_data["current_hn"] / dept_data["approve_hn"], 2)
                    if dept_data["approve_hn"]
                    else 0
                )
                usage_th = (
                    round(dept_data["current_th"] / dept_data["approve_th"], 2)
                    if dept_data["approve_th"]
                    else 0
                )

                dept_data.update(
                    {
                        "usage_rate": usage_rate,
                        "usage_hn": usage_hn,
                        "usage_th": usage_th,
                        "line_summary": True,
                    }
                )
                new_lines.append((0, 0, dept_data))
            if new_lines:
                self.write({"line_office_ids": new_lines})
        current_user_name = self.env.user.name
        now_str = fields.Datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        self.message_post(
            body=_(
                "Người dùng %s đã thực hiện tính toán lại định biên nhân sự dựa trên dữ liệu thực tế tại thời điểm %s."
            )
            % (current_user_name, now_str),
            subject=_("Tính toán lại định biên"),
        )
