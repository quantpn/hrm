from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    block_config_setting = fields.Integer(
        string="Block Config",
        config_parameter="sv_payroll.minutes_block_config",
        default=15,
    )
    block_unpaid_leave = fields.Integer(
        string="Block Unpaid Leave",
        config_parameter="sv_payroll.max_block_unpaid",
        default=8,
    )
    break_time = fields.Float(
        string="Break Time", default=1, config_parameter="sv_payroll.break_time"
    )

    paid_for_point_reward = fields.Float(
        string="Paid for point reward",
        config_parameter="sv_payroll.paid_for_point_reward",
    )
    forgot_clock_in = fields.Float(
        string="Forgot Clock In Point",
        config_parameter="sv_payroll.forgot_clockin",
        default=0.5,
    )
    block_count = fields.Float(
        string="Block Point", config_parameter="sv_payroll.block_count", default=0.5
    )
    half_day_off = fields.Float(
        string="Half Off Point", config_parameter="sv_payroll.half_day_off", default=1
    )
    full_day_off = fields.Float(
        string="Full Day Off Point",
        config_parameter="sv_payroll.full_day_off",
        default=1.5,
    )
