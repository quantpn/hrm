from odoo import models, fields, _
from datetime import date


class HrLeaveClearWizard(models.Model):
    _name = "hr.leave.clear.wizard"
    _description = "Wizard Clear Phép Năm Cũ"

    date_to_clear = fields.Date(
        string="Chốt phép đến hết ngày",
        default=lambda self: date(date.today().year, 3, 31),
    )
    line_ids = fields.One2many(
        "hr.leave.clear.wizard.line", "wizard_id", string="Chi tiết dự kiến clear"
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Nhân viên",
        help="Chọn nhân viên để chốt phép riêng (nếu để trống sẽ chốt toàn bộ)",
    )
    area_category_id = fields.Many2one("area.category", string="Khu vực")

    def action_compute_preview(self):
        """Tính toán nháp: Ưu tiên trừ Quỹ 5 năm trước (tối đa 1), sau đó đến Quỹ phép năm"""
        self.ensure_one()
        self.line_ids = [(5, 0, 0)]
        today = fields.Date.today()
        year = self.date_to_clear.year
        # months_passed: Số phép 'năm mới' đã được cộng tính đến hiện tại (T1, T2, T3...)
        months_passed = (
            today.month if today.year == year else (12 if today.year > year else 0)
        )
        emp_ids = []
        if self.area_category_id:
            emp_ids = (
                self.env["hr.employee"]
                .search(
                    [
                        ("active", "=", True),
                        ("area_category_id", "=", self.area_category_id.id),
                    ]
                )
                .ids
            )
        emp_ids = (
            [self.employee_id.id]
            if self.employee_id
            else self.env["hr.employee"].search([("active", "=", True)]).ids
        )
        # 1. Lấy tất cả Allocation KHTLN và KHTL5N (Giống báo cáo)
        self._cr.execute(
            """
            SELECT alloc.id, alloc.employee_id, alloc.number_of_days, plan.code as plan_code,
                   alloc.date_from, alloc.accrual_plan_id
            FROM hr_leave_allocation alloc
            JOIN hr_leave_accrual_plan plan ON plan.id = alloc.accrual_plan_id
            WHERE alloc.employee_id = ANY(%s)
              AND alloc.state = 'validate'
              AND plan.code IN ('KHTLN', 'KHTL5N')
        """,
            (emp_ids,),
        )
        all_allocs = self._cr.dictfetchall()

        # 2. Lấy tổng đã nghỉ từ trước đến ngày chốt
        self._cr.execute(
            """
            SELECT employee_id, SUM(number_of_days) as total_used
            FROM hr_leave
            WHERE employee_id = ANY(%s) AND state = 'validate'
              AND holiday_status_id IN (SELECT id FROM hr_leave_type WHERE x_leave_type_code = 'P')
              AND request_date_from <= %s
            GROUP BY employee_id
        """,
            (emp_ids, self.date_to_clear),
        )
        used_map = {r["employee_id"]: r["total_used"] for r in self._cr.dictfetchall()}

        lines = []
        for eid in emp_ids:
            emp_allocs = [a for a in all_allocs if a["employee_id"] == eid]
            if not emp_allocs:
                continue

            total_used = used_map.get(eid, 0.0)
            alloc_5n = next((a for a in emp_allocs if a["plan_code"] == "KHTL5N"), None)
            alloc_pn = next((a for a in emp_allocs if a["plan_code"] == "KHTLN"), None)

            # A. TÍNH TOÁN QUỸ PHÉP CHƯA SỬ DỤNG (unuse_leave)
            total_allocated = sum(a["number_of_days"] for a in emp_allocs)
            unuse_leave = total_allocated - total_used

            # B. TÍNH SỐ PHÉP NĂM MỚI (addition) - Phần này phải giữ lại, không được clear
            addition = 0.0
            if alloc_pn:
                s_date = alloc_pn["date_from"]
                for m in range(1, months_passed + 1):
                    if (
                        s_date.year < year
                        or (s_date.year == year and m > s_date.month)
                        or (
                            s_date.year == year
                            and m == s_date.month
                            and s_date.day == 1
                        )
                    ):
                        addition += 1.0

            total_need_to_clear = max(0, unuse_leave - addition)

            if total_need_to_clear > 0:
                remaining_to_clear = total_need_to_clear

                # --- ƯU TIÊN 1: TRỪ VÀO QUỸ 5 NĂM (KHTL5N) ---
                if alloc_5n:
                    # Nếu unuse_leave > 1, chỉ trừ tối đa 1.0 ngày
                    # Nếu unuse_leave <= 1, trừ sạch những gì còn trong quỹ 5n (nhưng không quá remaining_to_clear)
                    max_clear_5n = (
                        1.0 if unuse_leave > 1 else alloc_5n["number_of_days"]
                    )

                    # Số ngày thực tế trừ ở quỹ 5n
                    days_clear_5n = min(
                        remaining_to_clear, alloc_5n["number_of_days"], max_clear_5n
                    )

                    if days_clear_5n > 0:
                        lines.append(
                            (
                                0,
                                0,
                                {
                                    "allocation_id": alloc_5n["id"],
                                    "employee_id": eid,
                                    "accrual_plan_id": alloc_5n["accrual_plan_id"],
                                    "current_days": alloc_5n["number_of_days"],
                                    "days_to_clear": days_clear_5n,
                                },
                            )
                        )
                        remaining_to_clear -= days_clear_5n

                # --- ƯU TIÊN 2: TRỪ PHẦN CÒN LẠI VÀO QUỸ PHÉP NĂM (KHTLN) ---
                if remaining_to_clear > 0 and alloc_pn:
                    lines.append(
                        (
                            0,
                            0,
                            {
                                "allocation_id": alloc_pn["id"],
                                "employee_id": eid,
                                "accrual_plan_id": alloc_pn["accrual_plan_id"],
                                "current_days": alloc_pn["number_of_days"],
                                "days_to_clear": remaining_to_clear,
                            },
                        )
                    )

        self.line_ids = lines
        # return {
        #     'type': 'ir.actions.act_window',
        #     'res_model': 'hr.leave.clear.wizard',
        #     'res_id': self.id,
        #     'view_mode': 'form',
        #     'target': 'new',
        # }

    def action_confirm_clear(self):
        """Thực thi clear bằng cách update trực tiếp số ngày phân bổ"""
        for line in self.line_ids:
            alloc = line.allocation_id
            if not alloc:
                continue
            new_days = alloc.number_of_days - line.days_to_clear
            alloc.write(
                {
                    "number_of_days": new_days,
                    "nextcall": date(self.date_to_clear.year, 5, 1),
                    "already_accrued": True,
                }
            )

            alloc.message_post(
                body=_(
                    "Đã thực hiện Clear phép năm cũ qua Wizard.<br/>Số ngày cũ: <b>%s</b><br/>Số ngày clear: <b>%s</b><br/>Số ngày còn lại sau update: <b>%s</b>"
                )
                % (line.current_days, line.days_to_clear, new_days)
            )

        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Thành công!"),
                "message": _("Đã thực hiện clear xong."),
                "sticky": False,
                "type": "success",
                "next": {"type": "ir.actions.client", "tag": "reload"},
            },
        }


class HrLeaveClearWizardLine(models.TransientModel):
    _name = "hr.leave.clear.wizard.line"

    wizard_id = fields.Many2one("hr.leave.clear.wizard")
    allocation_id = fields.Many2one("hr.leave.allocation", "Phân bổ")
    employee_id = fields.Many2one("hr.employee", string="Nhân viên")
    accrual_plan_id = fields.Many2one("hr.leave.accrual.plan", string="Kế hoạch")
    current_days = fields.Float(string="Tổng phép hiện tại")
    days_to_clear = fields.Float(string="Số phép sẽ bị xóa")
