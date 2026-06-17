# -*- coding: utf-8 -*-
{
    "name": "sv_hr_org_chart",
    "description": """
    Draw org chart company->division->department->group
    """,
    "author": "VDX",
    "website": "https://vdx.vn/",
    "category": "Human Resources/Employees",
    "version": "19.0.1.0.0",
    "depends": ["base", "web", "hr", "hr_org_chart", "sv_hr"],
    "data": [
        # 'security/ir.model.access.csv',
        "views/sv_org_chart_action_views.xml",
        "views/report_pdf_orgchart_template.xml",
        "views/menuitem.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "sv_hr_org_chart/static/src/js/main.js",
            "sv_hr_org_chart/static/src/js/OrgChart.js",
            "sv_hr_org_chart/static/src/js/OrgChartRenderer.js",
            "sv_hr_org_chart/static/src/js/OrgChartEmployeeRenderer.js",
            "sv_hr_org_chart/static/src/js/OrgChartJobRenderer.js",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_renderer.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_employee_renderer.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_templates.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_division_templates.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_department_templates.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_division_sidebar.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_job_sidebar.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_job_renderer.xml",
            "sv_hr_org_chart/static/src/xml/sv_org_chart_hr_employee_sidebare.xml",
            "sv_hr_org_chart/static/src/css/custom.scss",
            "sv_hr_org_chart/static/src/css/org_chart_renderer.scss",
            "sv_hr_org_chart/static/src/css/org_chart_employee_renderer.scss",
            "sv_hr_org_chart/static/src/css/sv_org_chart_division_sidebar.scss",
        ],
    },
}
