from odoo import http
from odoo.http import request
from odoo.tools import pdf as odoo_pdf


class SvHrOrgChart(http.Controller):
    @http.route("/org-chart/companies", type="json", auth="user")
    def get_companies(self):
        Company = request.env["res.company"].sudo()
        Division = request.env["sv.division"].sudo()
        Department = request.env["hr.department"].sudo()

        root_companies = Company.search([("parent_id", "=", False)])
        result = []
        for company in root_companies:
            has_children = (
                Company.search_count([("parent_id", "=", company.id)])
                + Division.search_count([("company_id", "=", company.id)])
                + Department.search_count([("company_id", "=", company.id)])
            )

            result.append(
                {
                    "id": company.id,
                    "code": company.code,
                    "name": company.name,
                    "type": "res.company",
                    "logo": company.logo,
                    "has_children": has_children,
                }
            )
        return result

    @http.route("/org-chart/divisions", type="json", auth="user")
    def get_divisions(self):
        Division = request.env["sv.division"].sudo()
        Department = request.env["hr.department"].sudo()

        companies = request.env.companies

        root_divisions = Division.search([("company_id", "in", companies.ids)])
        result = []
        for division in root_divisions:
            has_children = Department.search_count([("division_id", "=", division.id)])

            result.append(
                {
                    "id": division.id,
                    "name": division.name,
                    "type": "sv.division",
                    "color": division.color,
                    "has_children": has_children > 0,
                }
            )

        return result

    @http.route("/org-chart/department-jobs", type="json", auth="user")
    def get_department_job(self):
        Department = request.env["hr.department"].sudo()
        companies = request.env.companies

        root_departments = Department.search([("company_id", "in", companies.ids)])
        result = []
        for department in root_departments:
            jobs = self.get_jobs(department_id=department.id)

            has_children = bool(jobs)

            result.append(
                {
                    "id": department.id,
                    "name": department.name,
                    "type": "hr.department",
                    "manager_id": department.manager_id.id,
                    "color": department.color,
                    "count_children": len(jobs),
                    "jobs": jobs if jobs else [],
                    "has_children": has_children,
                }
            )

        return result

    @http.route("/org-chart/group-jobs", type="json", auth="user")
    def get_group_job(self):
        Group = request.env["sv.employee.group"].sudo()
        companies = request.env.companies

        root_groups = Group.search([("company_id", "in", companies.ids)])
        result = []
        for group in root_groups:
            jobs = self.get_jobs(group_id=group.id)

            has_children = bool(jobs)

            result.append(
                {
                    "id": group.id,
                    "name": group.name,
                    "type": "sv.employee.group",
                    "manager_id": group.manager_id.id,
                    "color": group.color,
                    "count_children": len(jobs),
                    "jobs": jobs if jobs else [],
                    "has_children": has_children,
                }
            )

        return result

    def get_jobs(self, department_id=None, group_id=None):
        Jobs = request.env["hr.job"].sudo()
        root_jobs = (
            Jobs.search([("department_id", "=", department_id)])
            if department_id
            else Jobs.search([("group_id", "=", group_id)])
        )
        result = []
        for job in root_jobs:
            child_jobs = Jobs.search([("parent_id", "=", job.id)])
            job_nodes = [
                {
                    "id": child_job.id,
                    "name": child_job.name,
                    "position_code": child_job.position_code,
                    "department_id": child_job.department_id.id,
                    "group_id": child_job.group_id.id,
                    "type": "hr.job",
                    "color": child_job.color,
                }
                for child_job in child_jobs
            ]

            has_children = bool(job_nodes)

            result.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "position_code": job.position_code,
                    "department_id": job.department_id.id,
                    "group_id": job.group_id.id,
                    "type": "hr.job",
                    "color": job.color,
                    "count_children": len(child_jobs),
                    "child_jobs": job_nodes if child_jobs else [],
                    "has_children": has_children,
                }
            )

        return result

    @http.route("/org-chart/job-tree", type="json", auth="user")
    def job_tree(self, job_id):
        Job = request.env["hr.job"].sudo()

        def build_job_node(job):
            # Tìm nhân viên con có parent là employee hiện tại
            child_jobs = Job.search([("parent_id", "=", job.id)])
            child_nodes = (
                [build_job_node(child) for child in child_jobs] if child_jobs else []
            )
            return {
                "id": job.id,
                "name": job.name,
                "color": job.color,
                "position_code": job.position_code,
                "department_id": job.department_id.name,
                "group_id": job.group_id.name,
                "type": "hr.job",
                "children": child_nodes,
                "has_children": len(child_nodes) > 0,
            }

        root_job = Job.browse(int(job_id))
        if not root_job.exists():
            return {}

        return build_job_node(root_job)

    @http.route("/org-chart/departments", type="json", auth="user")
    def get_departments(self):
        Department = request.env["hr.department"].sudo()
        Group = request.env["sv.employee.group"].sudo()
        companies = request.env.companies

        root_departments = Department.search([("company_id", "in", companies.ids)])
        result = []
        for department in root_departments:
            groups = Group.search([("department_id", "=", department.id)])
            group_nodes = [
                {
                    "id": group.id,
                    "name": group.name,
                    "type": "sv.employee.group",
                    "manager_id": group.manager_id.id,
                    "color": group.color,
                }
                for group in groups
            ]

            has_children = bool(groups)

            result.append(
                {
                    "id": department.id,
                    "name": department.name,
                    "type": "hr.department",
                    "manager_id": department.manager_id.id,
                    "color": department.color,
                    "count_children": len(groups),
                    "groups": group_nodes if groups else [],
                    "has_children": has_children,
                }
            )

        return result

    @http.route("/org-chart/groups-not-department", type="json", auth="user")
    def get_groups_not_department(self):
        Group = request.env["sv.employee.group"].sudo()
        companies = request.env.companies

        root_groups = Group.search(
            [("company_id", "in", companies.ids), ("department_id", "=", False)]
        )
        result = []
        for group in root_groups:
            result.append(
                {
                    "id": group.id,
                    "name": group.name,
                    "type": "sv.employee.group",
                    "manager_id": group.manager_id.id,
                    "color": group.color,
                }
            )
        return result

    @http.route("/org-chart/departments-not-division", type="json", auth="user")
    def get_departments_not_division(self):
        Department = request.env["hr.department"].sudo()
        Group = request.env["sv.employee.group"].sudo()
        companies = request.env.companies

        root_departments = Department.search(
            [("company_id", "in", companies.ids), ("division_id", "=", False)]
        )
        result = []
        for department in root_departments:
            has_children = Department.search_count(
                [("parent_id", "=", department.id)]
            ) + Group.search_count([("department_id", "=", department.id)])

            result.append(
                {
                    "id": department.id,
                    "name": department.name,
                    "type": "hr.department",
                    "count_children": has_children,
                    "color": department.color,
                    "has_children": has_children > 0,
                }
            )
        return result

    @http.route("/org-chart/view-detail", type="json", auth="user")
    def view_detail(self, id_node, type_node):
        """
        Mở form view của một node trong cây tổ chức.
        """
        base_type = type_node.replace(".root", "")

        return {
            "type": "ir.actions.act_window",
            "res_model": base_type,
            "res_id": int(id_node),
            "views": [(False, "form")],  # False => view mặc định form
            "view_mode": "form",
            "target": "current",
        }

    @http.route("/org-chart/companies/company-tree", type="json", auth="user")
    def company_tree(self, company_id):
        def build_node(model, domain):
            records = request.env[model].sudo().search(domain)
            nodes = []

            for rec in records:
                child_nodes = []

                if model == "res.company":
                    child_nodes += build_node(
                        "res.company", [("parent_id", "=", rec.id)]
                    )
                    child_nodes += build_node(
                        "sv.division", [("company_id", "=", rec.id)]
                    )
                    child_nodes += build_node(
                        "hr.department",
                        [("company_id", "=", rec.id), ("division_id", "=", False)],
                    )
                elif model == "sv.division":
                    child_nodes += build_node(
                        "hr.department", [("division_id", "=", rec.id)]
                    )
                elif model == "hr.department":
                    # kiểm tra phòng ban con và nhóm
                    child_nodes += build_node(
                        "hr.department", [("parent_id", "=", rec.id)]
                    )
                    child_nodes += build_node(
                        "sv.employee.group", [("department_id", "=", rec.id)]
                    )

                node = {
                    "id": rec.id,
                    "name": rec.name,
                    "type": model,
                    "children": child_nodes,
                    "has_children": len(child_nodes) > 0,
                }
                nodes.append(node)
            return nodes

        company = request.env["res.company"].sudo().browse(int(company_id))
        root_node = {
            "id": company.id,
            "name": company.name,
            "type": "res.company.root",
            "children": build_node("res.company", [("parent_id", "=", company.id)])
            + build_node("sv.division", [("company_id", "=", company.id)])
            + build_node(
                "hr.department",
                [("company_id", "=", company.id), ("division_id", "=", False)],
            ),
        }
        root_node["has_children"] = len(root_node["children"]) > 0
        return root_node

    @http.route("/org-chart/build-tree", type="json", auth="user")
    def build_tree(self, id_node, type_node):
        # Cấu trúc định nghĩa mối quan hệ cha-con giữa các model
        model_map = {
            "res.company": [
                ("res.company", "parent_id"),
                ("sv.division", "company_id"),
                ("hr.department", "company_id"),
            ],
            "sv.division": [
                ("hr.department", "division_id"),
            ],
            "hr.department": [
                ("hr.department", "parent_id"),
                ("sv.employee.group", "department_id"),
            ],
        }

        def build_node(model, domain):
            records = request.env[model].sudo().search(domain)
            nodes = []

            for rec in records:
                child_nodes = []

                for child_model, field in model_map.get(model, []):
                    child_nodes += build_node(child_model, [(field, "=", rec.id)])

                node = {
                    "id": rec.id,
                    "name": rec.name,
                    "type": model,
                    "children": child_nodes,
                    "has_children": len(child_nodes) > 0,
                }
                nodes.append(node)
            return nodes

        root = request.env[type_node].sudo().browse(int(id_node))

        # Tự động lấy danh sách con từ bản đồ thay vì hardcode
        children = []
        for child_model, field in model_map.get(type_node, []):
            children += build_node(child_model, [(field, "=", root.id)])

        return {
            "id": root.id,
            "name": root.name,
            "type": type_node + ".root",
            "children": children,
            "has_children": len(children) > 0,
        }

    @http.route("/org-chart/employee-tree", type="json", auth="user")
    def employee_tree(self, employee_id):
        Employee = request.env["hr.employee"].sudo()
        Job = request.env["hr.job"].sudo()

        def build_employee_node(employee):
            # Tìm nhân viên con có parent là employee hiện tại
            child_employees = Employee.search([("parent_id", "=", employee.id)])
            child_nodes = [build_employee_node(child) for child in child_employees]

            job_name = (
                Job.search([("id", "=", employee.job_id.id)]).name
                if employee.job_id
                else ""
            )
            return {
                "id": employee.id,
                "name": employee.name,
                "job_name": job_name,
                "image_1920": employee.image_1920,
                "type": "hr.employee",
                "children": child_nodes,
                "has_children": len(child_nodes) > 0,
            }

        root_employee = Employee.browse(int(employee_id))
        if not root_employee.exists():
            return {}

        return build_employee_node(root_employee)

    @http.route("/org-chart/division-department", type="json", auth="user")
    def division_department(self):
        Division = request.env["sv.division"].sudo()
        Department = request.env["hr.department"].sudo()
        Group = request.env["sv.employee.group"].sudo()
        companies = request.env.companies

        # Lấy tất cả divisions trong công ty hiện tại
        root_divisions = Division.search([("company_id", "in", companies.ids)])
        result = []

        def build_department_node(department):
            """Đệ quy để lấy department con"""
            child_departments = Department.search([("parent_id", "=", department.id)])
            child_nodes = [build_department_node(child) for child in child_departments]
            employee_group = Group.search([("department_id", "=", department.id)])
            return {
                "id": department.id,
                "name": department.name,
                "type": "hr.department",
                "children": child_nodes,
                "color": department.color,
                "count_children": len(child_nodes) + len(employee_group),
                "has_children": len(child_nodes) > 0,
            }

        for division in root_divisions:
            # Lấy các phòng ban gốc trực thuộc division
            departments = Department.search(
                [("division_id", "=", division.id), ("parent_id", "=", False)]
            )
            department_nodes = [build_department_node(dep) for dep in departments]

            node = {
                "id": division.id,
                "name": division.name,
                "type": "sv.division",
                "children": department_nodes,
                "color": division.color,
                "count_children": len(department_nodes),
                "has_children": len(department_nodes) > 0,
            }
            result.append(node)
        return result

    @http.route("/org-chart/export-pdf/<int:company_id>", type="http", auth="user")
    def export_org_chart_pdf(self, company_id):
        company = request.env["res.company"].sudo().browse(company_id)
        if not company.exists():
            return request.not_found()

        # Gọi service dựng cây
        tree = request.env["hr.org.chart.service"].build_company_tree(company_id)

        html = request.env["ir.ui.view"]._render_template(
            "sv_hr_org_chart.org_chart_pdf_template",
            {
                "company": company,
                "tree": tree,
            },
        )

        pdf_file = odoo_pdf.run_wkhtmltopdf([html])

        return request.make_response(
            pdf_file,
            headers=[
                ("Content-Type", "application/pdf"),
                (
                    "Content-Disposition",
                    f'attachment; filename="so_do_{company.name}.pdf"',
                ),
            ],
        )
