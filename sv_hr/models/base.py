from odoo import models, fields
from datetime import datetime


class BaseModel(models.AbstractModel):
    _inherit = "base"

    def _export_rows(self, fields_to_export, *args, **kwargs):
        rows = super()._export_rows(fields_to_export, *args, **kwargs)
        for i, row in enumerate(rows):
            for j, field_path in enumerate(fields_to_export):
                field_name = field_path[0] if field_path else None
                if field_name in self._fields:
                    field_type = self._fields[field_name].type
                    if field_type == "date" and row[j]:
                        try:
                            date_val = fields.Date.from_string(row[j])
                            rows[i][j] = date_val.strftime("%d/%m/%Y")
                        except Exception:
                            pass
                    elif field_type == "datetime" and row[j]:
                        try:
                            datetime_val = fields.Datetime.from_string(row[j])
                            rows[i][j] = datetime_val.strftime("%d/%m/%Y %H:%M")
                        except Exception:
                            pass
        return rows


class BaseImportPatch(models.TransientModel):
    _inherit = "base_import.import"

    def _convert_import_data(self, *args, **kwargs):
        """Tự động chuyển định dạng ngày/giờ từ file Excel dạng dd/mm/YYYY về chuẩn Odoo."""
        if len(args) == 2:
            field, value = args
        elif len(args) >= 4:
            field, value = args[:2]
        else:
            return super()._convert_import_data(*args, **kwargs)

        print(">>> _convert_import_data:", field, value)

        if not value:
            return super()._convert_import_data(*args, **kwargs)

        field_type = getattr(field, "ttype", None)
        if field_type in ("date", "datetime"):
            val = str(value).strip()
            formats = [
                "%d/%m/%Y %H:%M:%S",
                "%d/%m/%Y %H:%M",
                "%d/%m/%Y",
            ]
            for fmt in formats:
                try:
                    dt = datetime.strptime(val, fmt)
                    if field_type == "date":
                        return dt.date().strftime("%Y-%m-%d")
                    return dt.strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    continue

        return super()._convert_import_data(*args, **kwargs)
