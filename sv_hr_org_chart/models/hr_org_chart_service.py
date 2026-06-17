from odoo import models, api


class HrOrgChartService(models.AbstractModel):
    _name = "hr.org.chart.service"
    _description = "Sơ đồ tổ chức - Logic dựng cây"

    @api.model
    def build_company_tree(self, company_id):
        def build_node(model, domain):
            records = self.env[model].sudo().search(domain)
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
                        "hr.department", [("company_id", "=", rec.id)]
                    )
                elif model == "sv.division":
                    child_nodes += build_node(
                        "hr.department", [("division_id", "=", rec.id)]
                    )
                elif model == "hr.department":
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

        company = self.env["res.company"].sudo().browse(int(company_id))
        root_node = {
            "id": company.id,
            "name": company.name,
            "type": "res.company.root",
            "children": build_node("res.company", [("parent_id", "=", company.id)])
            + build_node("sv.division", [("company_id", "=", company.id)])
            + build_node("hr.department", [("company_id", "=", company.id)]),
        }
        root_node["has_children"] = len(root_node["children"]) > 0
        return root_node
