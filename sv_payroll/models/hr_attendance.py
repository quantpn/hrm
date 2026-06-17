from odoo import fields, models, api


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    block_late_value = fields.Integer(
        string="Block Late Value", compute="compute_block_config", store=True
    )
    block_early_value = fields.Integer(
        string="Block Early Value", compute="compute_block_config", store=True
    )
    minutes_late_early = fields.Integer(
        string="Minutes Late Early", compute="compute_block_config", store=True
    )

    @api.depends("check_in", "check_out", "checkin_ref", "checkout_ref")
    def compute_block_config(self):
        # Get configuration parameters once
        block_minutes_config = int(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sv_payroll.minutes_block_config")
        )
        max_block = int(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sv_payroll.max_block_unpaid")
        )
        max_minutes = block_minutes_config * max_block

        for rec in self:
            # Initialize values
            rec.block_late_value = 0
            rec.block_early_value = 0
            rec.minutes_late_early = 0

            if not all(
                [rec.check_in, rec.check_out, rec.checkin_ref, rec.checkout_ref]
            ):
                continue

            check_in_time = rec.convert_time_to_float(rec.check_in.time()) + 7
            check_out_time = rec.convert_time_to_float(rec.check_out.time()) + 7

            def calculate_block_value(actual_time, reference_time, is_late=True):
                if (is_late and actual_time > reference_time) or (
                    not is_late and actual_time < reference_time
                ):
                    minutes_diff = abs(actual_time - reference_time) * 60
                    if minutes_diff <= max_minutes:
                        block = min(
                            max_block,
                            int((minutes_diff - 0.01) // block_minutes_config) + 1,
                        )
                        return {"block": block, "minutes": minutes_diff}
                    return {"block": -1, "minutes": 0}
                return {"block": None, "minutes": 0}

            rec.block_late_value = calculate_block_value(
                check_in_time, rec.checkin_ref, is_late=True
            )["block"]
            rec.minutes_late_early += calculate_block_value(
                check_in_time, rec.checkin_ref, is_late=True
            )["minutes"]

            if check_out_time < rec.checkout_morning_ref:
                rec.block_early_value = calculate_block_value(
                    check_out_time, rec.checkout_morning_ref, is_late=False
                )["block"]
                rec.minutes_late_early += calculate_block_value(
                    check_out_time, rec.checkout_morning_ref, is_late=False
                )["minutes"]
            elif check_out_time < rec.checkout_ref:
                rec.block_early_value = calculate_block_value(
                    check_out_time, rec.checkout_ref, is_late=False
                )["block"]
                rec.minutes_late_early += calculate_block_value(
                    check_out_time, rec.checkout_ref, is_late=False
                )["minutes"]
