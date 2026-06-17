from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class HrCompensatoryRest(models.Model):
    _name = "hr.compensatory.rest"
    _description = "Theo dõi số dư nghỉ bù tồn đọng"

    allocation_id = fields.Many2one(
        "hr.leave.allocation", string="Đơn phân bổ", index=True
    )
    year = fields.Integer(
        string="Năm tồn",
        required=True,
        default=lambda self: fields.Date.today().year - 1,
    )
    rest_hours = fields.Float(string="Số giờ tồn", default=0.0)

    _sql_constraints = [
        (
            "allocation_year_unique",
            "unique(allocation_id, year)",
            "Mỗi Đơn phân bổ chỉ có một bản ghi tồn đọng cho mỗi năm!",
        )
    ]

    @api.model
    def _cron_close_yearly_compensatory_rest(self):
        """
        Chạy vào 01/01 hàng năm:
        Tồn chốt = Max(0, Tổng giờ được phân bổ - Tổng giờ đã nghỉ thực tế)
        """
        cr = self.env.cr
        # Năm vừa đi qua (năm cần chốt)
        year_to_close = fields.Date.today().year - 1
        # SQL tối ưu sử dụng CTE
        query = """
                WITH total_allocation AS (
                    -- 1. Tổng số giờ được cấp trong các đơn phân bổ NB (Validate)
                    SELECT employee_id, SUM(COALESCE(number_of_hours_display, 0)) as total_allocated
                    FROM hr_leave_allocation
                    WHERE state = 'validate'
                      AND holiday_status_id IN (SELECT id FROM hr_leave_type WHERE x_leave_type_code = 'NB')
                    GROUP BY employee_id
                ),
                total_used AS (
                    -- 2. Tổng số giờ đã nghỉ từ trước đến nay (Lấy tất cả đơn bất kể năm)
                    SELECT employee_id, SUM(ABS(COALESCE(number_of_hours, 0))) as total_used
                    FROM hr_leave
                    WHERE state = 'validate'
                      AND holiday_status_id IN (SELECT id FROM hr_leave_type WHERE x_leave_type_code = 'NB')
                    GROUP BY employee_id
                ),
                target_allocations AS (
                    -- 3. Tìm đơn Allocation NB mới nhất để lưu vết
                    SELECT DISTINCT ON (employee_id) id, employee_id
                    FROM hr_leave_allocation
                    WHERE state = 'validate'
                      AND holiday_status_id IN (SELECT id FROM hr_leave_type WHERE x_leave_type_code = 'NB')
                    ORDER BY employee_id, id DESC
                )
                SELECT
                    ta.id as allocation_id,
                    ta.employee_id,
                    GREATEST(0, COALESCE(al.total_allocated, 0) - COALESCE(us.total_used, 0)) as final_rest
                FROM target_allocations ta
                LEFT JOIN total_allocation al ON al.employee_id = ta.employee_id
                LEFT JOIN total_used us ON us.employee_id = ta.employee_id
            """

        cr.execute(query)
        results = cr.dictfetchall()

        if not results:
            _logger.info("Không tìm thấy dữ liệu quỹ nghỉ bù để thực hiện chốt sổ.")
            return

        to_create = []
        for row in results:
            # Luôn tạo bản ghi tồn (kể cả bằng 0) để làm mốc lịch sử cho năm đó
            to_create.append(
                {
                    "allocation_id": row["allocation_id"],
                    "year": year_to_close,
                    "rest_hours": round(row["final_rest"], 2),
                }
            )

        if to_create:
            # Xóa các bản ghi trùng năm nếu chạy lại cron
            self.search([("year", "=", year_to_close)]).unlink()
            self.create(to_create)
            _logger.info(
                "Đã chốt tồn nghỉ bù thành công cho %s nhân viên.", len(to_create)
            )
