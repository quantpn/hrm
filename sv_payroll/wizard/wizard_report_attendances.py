from datetime import datetime
from odoo import models, fields


class WizardReportAttendances(models.TransientModel):
    _name = "wizard.report.attendances"
    _description = "Wizard Report Attendances"

    filter_date = fields.Date(string="From Date", required=True)

    def print_report(self):
        return self.env.ref(
            "sv_payroll.wizard_report_attendances_payroll_action"
        ).report_action(self)

    def get_data_for_attendances_report(self):
        result = {}

        query = """
                WITH AttendanceSummary AS (SELECT he.employee_code                                                    AS emp_code,
                                                  he.name                                                             AS emp_name,
                                                  hp.diligence_bonus                                                  AS diligence_bonus,
                                                  SUM(ar.regular_working)                                             AS total_regular_work,
                                                  SUM(CASE WHEN ar.public_holiday = TRUE THEN 1 ELSE 0 END)           AS total_holiday,
                                                  SUM(ar.day_off_with_pay)                                            AS total_leave_paid,
                                                  SUM(ar.worked_hours_ot_sat_sun)                                     AS total_ot_restday,
                                                  SUM(CASE
                                                          WHEN ar.day_off_without_pay = 0.5 OR ar.day_off_with_pay = 0.5
                                                              THEN 0.5
                                                          ELSE 0 END)                                                 AS total_half_day_off,
                                                  SUM(ar.day_off_without_pay)                                         AS total_dowp,
                                                  SUM(ar.minutes_late_early)                                          AS total_minutes_late_early,
                                                  SUM(ar.block_late) + SUM(ar.block_early)                            AS total_block_late_early,
                                                  SUM(CASE WHEN ar.block_late > 0 THEN 1 ELSE 0 END + CASE
                                                                                                          WHEN ar.block_early > 0
                                                                                                              THEN 1
                                                                                                          ELSE 0 END) AS total_late_early_instances,
                                                  SUM(CASE WHEN ar.qcc = TRUE THEN 1 ELSE 0 END)                      AS total_qcc,
                                                  SUM((ar.worked_hours_ot_sat_sun + ar.worked_hours_ot_daily) * 60)   AS total_ot_minutes,
                                                  SUM(ar.attendance_points)                                           AS total_attendance_points,
                                                  SUM(ar.regular_working) +
                                                  SUM(CASE WHEN ar.public_holiday = TRUE THEN 1 ELSE 0 END) +
                                                  SUM(ar.day_off_with_pay) -
                                                  SUM(CASE
                                                          WHEN ar.day_off_without_pay = 0.5 OR ar.day_off_with_pay = 0.5
                                                              THEN 0.5
                                                          ELSE 0 END)                                                 AS total_working_days,
                                                  GREATEST(
                                                          SUM(ar.regular_working) +
                                                          SUM(CASE WHEN ar.public_holiday = TRUE THEN 1 ELSE 0 END) +
                                                          SUM(ar.day_off_with_pay) -
                                                          SUM(CASE
                                                                  WHEN ar.day_off_without_pay = 0.5 OR ar.day_off_with_pay = 0.5
                                                                      THEN 0.5
                                                                  ELSE 0 END) -
                                                          SUM(ar.regular_working),
                                                          0
                                                  )                                                                   AS total_days_off,
                                                  SUM(ar.regular_working) +
                                                  SUM(CASE WHEN ar.public_holiday = TRUE THEN 1 ELSE 0 END) +
                                                  SUM(ar.day_off_with_pay) -
                                                  SUM(CASE
                                                          WHEN ar.day_off_without_pay = 0.5 OR ar.day_off_with_pay = 0.5
                                                              THEN 0.5
                                                          ELSE 0 END) -
                                                  (SUM(CASE WHEN ar.qcc = TRUE THEN 1 ELSE 0 END) / 2)                AS cal_salary_time,
                                                  hd.name                                                             AS department,
                                                  hp.sum_meal_allowance * 30000                                       AS allowance_meal,
                                                  SUM(CASE WHEN ar.working_schedule = 'work' THEN 1 ELSE 0 END)       AS total_working_schedule
                                           FROM attendance_rate ar
                                                    LEFT JOIN hr_payslip AS hp ON hp.id = ar.payslip_id
                                                    LEFT JOIN hr_employee AS he ON he.id = hp.employee_id
                                                    LEFT JOIN hr_department hd ON hd.id = he.department_id
                                            -- WHERE %s between hp.date_from and hp.date_to
                                           GROUP BY he.employee_code, he.name, hp.diligence_bonus, hd.name,
                                                    hp.sum_meal_allowance)
                SELECT emp_code,
                       emp_name,
                       total_regular_work,
                       total_holiday,
                       total_leave_paid,
                       total_ot_restday,
                       total_half_day_off,
                       total_working_days,
                       total_days_off,
                       total_minutes_late_early,
                       total_block_late_early,
                       total_late_early_instances,
                       total_qcc,
                       total_ot_minutes,
                       total_attendance_points,
                       diligence_bonus,
                       total_dowp + total_qcc / 2 AS day_off_kpi,
                       CASE
                           WHEN total_days_off < 3 THEN total_working_schedule
                           ELSE total_regular_work - total_dowp + total_qcc / 2
                           END                    AS attendance_kpi,
                       cal_salary_time,
                       department ->>'vi_VN'  AS department_name,
                       allowance_meal as allowance_meal
                FROM AttendanceSummary;
                """

        self.env.cr.execute(query)
        raw_results = self.env.cr.dictfetchall()
        result.update(
            {
                "data": raw_results,
                "filter_date": self.filter_date.strftime("%m-%Y"),
                "date_now": datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
            }
        )
        return result
