import base64
import xlrd
from odoo import models, fields
from odoo.exceptions import ValidationError, UserError


class PersonalSalesWizard(models.TransientModel):
    _name = "personal.sales.wizard"
    _description = "Import Excel cho doanh số cửa hàng"

    file = fields.Binary(string="Tệp Excel (.xls hoặc .xlsx)", required=True)
    file_name = fields.Char(string="Tên file")

    def action_import(self):
        if not self.file:
            raise UserError("Vui lòng tải lên tệp Excel")

        try:
            data = base64.b64decode(self.file)
            wb = xlrd.open_workbook(file_contents=data)
            sheet = wb.sheet_by_index(0)
        except Exception as e:
            raise UserError(f"Lỗi khi đọc file Excel: {e}") from e

        plan_id = self.env.context.get("active_id")
        plan = self.env["staffing.plan"].browse(plan_id)

        plan.personal_sales_ids.unlink()
        for row in range(1, sheet.nrows):
            code = sheet.cell(row, 0).value
            sales = sheet.cell(row, 2)
            if sales.ctype in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_DATE):
                sales = float(sales.value)
            else:
                raise ValidationError(
                    f"Dòng {row + 1} - Cột Doanh số cá nhân không phải số!"
                )

            group_id = (
                self.env["sv.employee.group"]
                .search([("group_code", "=", code)], limit=1)
                .id
            )
            if not group_id:
                raise ValidationError(f"Không tìm thấy chi nhánh có mã {code}")

            plan.personal_sales_ids.create(
                {"group_id": group_id, "sales": sales, "plan_id": plan_id}
            )

        return {"type": "ir.actions.act_window_close"}
