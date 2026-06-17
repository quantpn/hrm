from odoo import models, fields, api
from datetime import date, timedelta
from calendar import monthrange


class HrContract(models.Model):
    _inherit = "hr.version"

    adjust_salary_transfer_ids = fields.One2many(
        "staff.transfer",
        "contract_id",
        string="Tờ trình điều chỉnh lương đã duyệt",
        domain=[("type", "=", "adjust_salary"), ("state", "=", "approved")],
        help="Danh sách các tờ trình điều chỉnh lương đã duyệt thuộc hợp đồng này",
    )

    def get_social_insurance_wage(self, month, year):
        """
        Trả về mức lương cơ bản dùng để đóng BHXH trong tháng/năm được truyền vào.
        Ưu tiên lấy từ tờ trình điều chỉnh lương gần nhất có ngày hiệu lực < ngày 15 của tháng đó.
        Nếu không có thì lấy wage của hợp đồng.
        """
        self.ensure_one()
        target_day = date(year, month, 15)
        valid_transfers = self.adjust_salary_transfer_ids.filtered(
            lambda t: (
                t.state == "approved"
                and t.effective_date
                and t.effective_date <= target_day
            )
        )
        sorted_transfers = valid_transfers.sorted(
            key=lambda t: t.effective_date, reverse=True
        )
        if sorted_transfers:
            return sorted_transfers[0].wage or 0.0
        return self.wage or 0.0

    @api.model
    def count_social_insurance_wage(self, contract_id=None, month=None, year=None):
        """
        Nhận list contract_id và trả về map contract_id : mức lương cơ bản đóng BHXH
        Logic: lấy tờ trình điều chỉnh lương đã duyệt gần nhất có ngày hiệu lực <= ngày 15 của tháng đó.
        Nếu không có thì lấy wage của hợp đồng.
        """
        today = date.today()
        month = month or today.month
        year = year or today.year
        target_day = date(year, month, 15)

        result = {}
        if contract_id:
            contracts = self.env["hr.version"].browse(contract_id)
            for rec in contracts:
                if rec.employee_id and rec.employee_id.insurance_status == "paying":
                    # insurance = self.env['sv.social.insurance'].search([('employee_id', '=', rec.employee_id.id), ('date_start', '<=', target_day)], order='date_start desc', limit=1)
                    # if insurance and insurance.insurance_status == 'paying':
                    valid_transfers = rec.adjust_salary_transfer_ids.filtered(
                        lambda t: (
                            t.state == "approved"
                            and t.effective_date
                            and t.effective_date <= target_day
                        )
                    )
                    sorted_transfers = valid_transfers.sorted(
                        key=lambda t: t.effective_date, reverse=True
                    )
                    wage_bhxh = (
                        sorted_transfers[0].wage or 0.0
                        if sorted_transfers
                        else rec.wage or 0.0
                    )
                else:
                    wage_bhxh = 0.0
                result[rec.id] = wage_bhxh

        return result

    def _get_actual_work_days(self, employee_id, start_date, end_date):
        """
        Hàm phụ trợ đếm tổng công thực tế từ hr.attendance trong một khoảng thời gian.
        """
        attendances = (
            self.env["hr.attendance"]
            .sudo()
            .search(
                [
                    ("employee_id", "=", employee_id),
                    ("attendance_date", ">=", start_date),
                    ("attendance_date", "<=", end_date),
                ]
            )
        )
        # Tổng hợp các loại công tính lương
        return sum(
            (att.work_normal or 0.0)
            + (att.is_holiday or 0.0)
            + (att.leave_day or 0.0)
            + (att.off_day or 0.0)
            for att in attendances
        )

    @api.model
    def count_salary_components(self, contract_ids=None, month=None, year=None):
        today = date.today()
        month = int(month or today.month)
        year = int(year or today.year)
        days_in_month = monthrange(year, month)[1]
        month_start = date(year, month, 1)
        month_end = date(year, month, days_in_month)
        # 1. Lấy công chuẩn để làm mẫu số
        standard_work_map = self.env["hr.version"].count_standard_work(
            contract_ids, month=month, year=year
        )
        result = {}
        contracts = self.env["hr.version"].browse(contract_ids) if contract_ids else []
        fields_map = [
            ("Lương cơ bản", "wage"),
            ("Lương hiệu suất", "performance_salary"),
            ("Hỗ trợ ăn ca", "shift_meal_allowance"),
            ("Hỗ trợ xăng xe", "fuel_allowance"),
            ("Hỗ trợ điện thoại", "phone_allowance"),
            ("Hỗ trợ đi lại", "travel_allowance"),
            ("Thưởng hiệu quả công việc", "performance_bonus"),
            ("Phụ cấp Máy tính", "computer_allowance"),
            ("Phụ cấp CCDC khác", "tools_allowance"),
            ("PC kiêm nhiệm", "concurrent_allowance"),
            ("PC đặc thù", "special_allowance"),
            ("Phụ cấp khác 1", "other_one_allowance"),
            ("Phụ cấp khác 2", "other_two_allowance"),
            ("Phụ cấp khác 3", "other_three_allowance"),
            ("Phụ cấp ca đêm", "night_shift_allowance"),
            ("Phụ cấp lưu trú", "accommodation_allowance"),
            ("Phụ cấp cung đường", "road_allowance"),
            ("PC thu ngân", "cashier_allowance"),
            ("PC tăng ca", "overtime_allowance"),
        ]

        for rec in contracts:
            # 2. Xác định các giai đoạn (Periods) trong tháng dựa trên tờ trình thay đổi lương
            transfers = rec.adjust_salary_transfer_ids.filtered(
                lambda t: (
                    t.state == "approved"
                    and t.effective_date
                    and t.effective_date <= month_end
                    and (not t.expiration_date or t.expiration_date >= month_start)
                )
            ).sorted(key=lambda t: t.effective_date)
            periods = []
            current_date = month_start
            for t in transfers:
                t_eff = max(t.effective_date, month_start)
                t_exp = min(t.expiration_date or month_end, month_end)
                if t_eff > current_date:
                    periods.append((current_date, t_eff - timedelta(days=1), rec))
                periods.append((t_eff, t_exp, t))
                current_date = t_exp + timedelta(days=1)
                if current_date > month_end:
                    break
            if current_date <= month_end:
                periods.append((current_date, month_end, rec))

            # 3. Phân tích biến động từng loại phụ cấp trong tháng (Tìm danh sách 0 <-> X)
            fields_to_calc_by_work = set()
            for _, field in fields_map:
                # Lấy tất cả các giá trị của field này từ tất cả các nguồn (Hợp đồng gốc + Tờ trình) trong tháng
                all_values_in_month = [getattr(p[2], field) or 0.0 for p in periods]
                has_zero = 0.0 in all_values_in_month
                has_value = any(v > 0 for v in all_values_in_month)
                # Nếu trong tháng có lúc bằng 0 và có lúc > 0 thì đánh dấu tính theo CÔNG
                if has_zero and has_value:
                    fields_to_calc_by_work.add(field)
            # 4. Tính toán giá trị thực tế và giá trị thỏa thuận
            values = {field: 0.0 for _, field in fields_map}
            actual_values = {f"actual_{field}": 0.0 for _, field in fields_map}
            std_work = standard_work_map.get(rec.id, 0.0)
            # Lưu mức thỏa thuận cao nhất cho các trường có biến động 0-X
            max_contract_val = dict.fromkeys(fields_to_calc_by_work, 0.0)
            for start, end, source in periods:
                num_days_in_period = (end - start).days + 1
                for _, field in fields_map:
                    current_val = getattr(source, field) or 0.0
                    if field in fields_to_calc_by_work:
                        # Ghi nhận mức thỏa thuận cao nhất xuất hiện trong tháng
                        if current_val > max_contract_val[field]:
                            max_contract_val[field] = current_val
                        # Tính toán số tiền thực hưởng dựa trên ngày CÔNG thực tế trong giai đoạn
                        if std_work > 0:
                            actual_work = self._get_actual_work_days(
                                rec.employee_id.id, start, end
                            )
                            actual_values[f"actual_{field}"] += (
                                current_val * actual_work
                            ) / std_work
                    else:
                        # Trường hợp cố định: Tính tỉ lệ theo NGÀY LỊCH và cộng vào key gốc
                        values[field] += (
                            current_val * num_days_in_period
                        ) / days_in_month
            # 5. Làm tròn và Gộp kết quả cuối cùng
            final_values = {}
            for _, field in fields_map:
                if field in fields_to_calc_by_work:
                    # Phụ cấp biến động: Key gốc là mức Max, actual_ là số thực tính
                    final_values[field] = round(max_contract_val[field], 0)
                    final_values[f"actual_{field}"] = round(
                        actual_values[f"actual_{field}"], 0
                    )
                else:
                    # Phụ cấp ổn định: Key gốc là số thực tính theo ngày lịch, actual_ mặc định 0
                    final_values[field] = round(values[field], 0)
                    final_values[f"actual_{field}"] = 0.0
            result[rec.id] = final_values
        return result

    def action_create_salary_adjustment(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "sv_hr_custom.action_staff_transfer_adjust_salary"
        )
        action["view_mode"] = "form"
        action["views"] = [
            (
                self.env.ref("sv_hr_custom.view_staff_transfer_form_adjust_salary").id,
                "form",
            )
        ]
        action["target"] = "current"
        action["context"] = {
            "default_employee_id": self.employee_id.id,
            "default_type": "adjust_salary",
            # 'default_contract_id': self.id,
        }

        return action
