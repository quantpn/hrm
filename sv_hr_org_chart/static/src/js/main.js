/** @odoo-module **/
import { registry } from "@web/core/registry";
import { OrgChart, OrgChartDivision, OrgChartDepartment, OrgChartDepartmentChart,  HrEmployeeOrgChartOwl, HrJobOrgChartOwl} from "./OrgChart";


registry.category("actions").add("sv_hr_org_chart.org_chart", OrgChart);
registry.category("actions").add("sv_hr_org_chart.org_chart_division", OrgChartDivision);
registry.category("actions").add("sv_hr_org_chart.org_chart_department", OrgChartDepartment);
registry.category("actions").add("sv_hr_org_chart.org_chart_department_chart", OrgChartDepartmentChart);
//registry.category("actions").add("sv_hr_org_chart.hr_employee_org_chart_owl", HrJobOrgChartOwl);
registry.category("actions").add("sv_hr_org_chart.hr_job_org_chart_owl", HrJobOrgChartOwl);
