/** @odoo-module **/

import { Component, useState, onWillStart, onMounted, onWillUnmount } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { OrgChartRenderer } from "./OrgChartRenderer";
import { OrgChartEmployeeRenderer } from "./OrgChartEmployeeRenderer";
import { OrgChartJobRenderer } from "./OrgChartJobRenderer";

export class OrgChart extends Component {
    static template = "sv_hr_org_chart.OrgChartTemplate";
    static components = { OrgChartRenderer };

    setup() {
        this.state = useState({
            companies: [],
            tree: null,
        });

        onWillStart(async () => {
            const companies = await rpc("/org-chart/companies");
            this.state.companies = companies;
        });
    }

    async viewCompanyTree(company) {
        const tree = await rpc("/org-chart/companies/company-tree", { company_id: company.id });
        this.state.tree = { ...tree };
    }

    async exportOrgChart(company) {
        window.open(`/org-chart/export-pdf/${company.id}`, '_blank');
    }

}

export class OrgChartDivision extends Component{
    static template = "sv_hr_org_chart.OrgChartDivisionTemplate"
    static components = { OrgChartRenderer };
    setup() {
        this.state = useState({
            divisions: [],
            tree: null,
        });

        this.colors = {
            0: "#FFFFFF",   // No color (trắng)
            1: "#FF0000",   // Red
            2: "#FFA500",   // Orange
            3: "#FFFF00",   // Yellow
            4: "#00FFFF",   // Cyan
            5: "#800080",   // Purple
            6: "#FFEBCD",   // Almond
            7: "#008080",   // Teal
            8: "#0000FF",   // Blue
            9: "#E30B5D",   // Raspberry
            10: "#008000",  // Green
            11: "#EE82EE",  // Violet
        };

        onWillStart(async () => {
            const divisions = await rpc("/org-chart/divisions");
            this.state.divisions = divisions;
        });
    }

    async ViewDivisionTree(division_id, division_type){
        const tree = await rpc("/org-chart/build-tree", { id_node: division_id, type_node:division_type});
        this.state.tree = { ...tree };
    }
}

export class OrgChartDepartment extends Component{
    static template = "sv_hr_org_chart.OrgChartDepartmentTemplate"
    static components = { OrgChartRenderer };
    setup() {
        this.state = useState({
            departments: [],
            tree: null,
        });

        this.colors = {
            0: "#FFFFFF",   // No color (trắng)
            1: "#FF0000",   // Red
            2: "#FFA500",   // Orange
            3: "#FFFF00",   // Yellow
            4: "#00FFFF",   // Cyan
            5: "#800080",   // Purple
            6: "#FFEBCD",   // Almond
            7: "#008080",   // Teal
            8: "#0000FF",   // Blue
            9: "#E30B5D",   // Raspberry
            10: "#008000",  // Green
            11: "#EE82EE",  // Violet
        };

        onWillStart(async () => {
            const departments = await rpc("/org-chart/departments");
            this.state.departments = departments;
        });
    }

    async ViewDepartmentTree(department_id, department_type){
        const tree = await rpc("/org-chart/build-tree", { id_node: department_id, type_node:department_type});
        this.state.tree = { ...tree };
    }
}

export class OrgChartDepartmentChart extends Component {
    static template = "sv_hr_org_chart.OrgChartDivisionSidebar";
    static components = { OrgChartRenderer };
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        updateActionState: { type: Function, optional: true },
        className: { type: String, optional: true },
        globalState: { type: Object, optional: true },
    };
    setup() {
        this.state = useState({
            divisions: [],
            departments: [],
            tree: null,
            expandedNodes: new Set(),
        });

        this.colors = {
            0: "#3f3f3f",   // No color (trắng)
            1: "#FF0000",   // Red
            2: "#FFA500",   // Orange
            3: "#FFFF00",   // Yellow
            4: "#00FFFF",   // Cyan
            5: "#800080",   // Purple
            6: "#FFEBCD",   // Almond
            7: "#008080",   // Teal
            8: "#0000FF",   // Blue
            9: "#E30B5D",   // Raspberry
            10: "#008000",  // Green
            11: "#EE82EE",  // Violet
        };

        onWillStart(async () => {
            const divisions = await rpc("/org-chart/division-department");
            this.state.divisions = divisions;
        });

        onWillStart(async () => {
            const departments = await rpc("/org-chart/departments-not-division");
            this.state.departments = departments;
        });

        // --- Sidebar resizer ---
        let isResizing = false;
        let sidebar, resizer;

        onMounted(() => {
            sidebar = document.getElementById("sidebar");
            resizer = document.getElementById("resizer");

            if (resizer) {
                resizer.addEventListener("mousedown", (e) => {
                    isResizing = true;
                    document.body.style.cursor = "col-resize";
                });
            }

            document.addEventListener("mousemove", resizeHandler);
            document.addEventListener("mouseup", stopResize);
        });

        onWillUnmount(() => {
            document.removeEventListener("mousemove", resizeHandler);
            document.removeEventListener("mouseup", stopResize);
        });

        const resizeHandler = (e) => {
            if (!isResizing) return;
            let newWidth = e.clientX;
            if (newWidth < 200) newWidth = 200;
            if (newWidth > 600) newWidth = 600;
            sidebar.style.width = newWidth + "px";
        };

        const stopResize = () => {
            isResizing = false;
            document.body.style.cursor = "default";
        };
    }

    toggleNode(id){
        if(this.state.expandedNodes.has(id)){
            this.state.expandedNodes.delete(id);
        }else{
            this.state.expandedNodes.add(id);

        }
    }

    isExpanded(id){
        return this.state.expandedNodes.has(id);
    }

    async ViewDivisionTree(division_id, division_type){
        const tree = await rpc("/org-chart/build-tree", { id_node: division_id, type_node:division_type});
        this.state.tree = { ...tree };

    }

    async ViewDepartmentTree(department_id, department_type){
        const tree = await rpc("/org-chart/build-tree", { id_node: department_id, type_node:department_type});
        this.state.tree = { ...tree };
    }



}

export class HrEmployeeOrgChartOwl extends Component {
    static template = "sv_hr_org_chart.HrEmployeeOrgChartOwlSidebar";
    static components = { OrgChartEmployeeRenderer };
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        updateActionState: { type: Function, optional: true },
        className: { type: String, optional: true },
        globalState: { type: Object, optional: true },
    };
    setup() {
        this.state = useState({
            departments: [],
            groups: [],
            tree: null,
            expandedNodes: new Set(),
        });

        this.colors = {
            0: "#3f3f3f",   // No color (trắng)
            1: "#FF0000",   // Red
            2: "#FFA500",   // Orange
            3: "#FFFF00",   // Yellow
            4: "#00FFFF",   // Cyan
            5: "#800080",   // Purple
            6: "#FFEBCD",   // Almond
            7: "#008080",   // Teal
            8: "#0000FF",   // Blue
            9: "#E30B5D",   // Raspberry
            10: "#008000",  // Green
            11: "#EE82EE",  // Violet
        };

        onWillStart(async () => {
            const departments = await rpc("/org-chart/departments");
            this.state.departments = departments;
        });

        onWillStart(async () => {
            const groups = await rpc("/org-chart/groups-not-department");
            this.state.groups = groups;
        });

        // --- Sidebar resizer ---
        let isResizing = false;
        let sidebar, resizer;

        onMounted(() => {
            sidebar = document.getElementById("sidebar");
            resizer = document.getElementById("resizer");

            if (resizer) {
                resizer.addEventListener("mousedown", (e) => {
                    isResizing = true;
                    document.body.style.cursor = "col-resize";
                });
            }

            document.addEventListener("mousemove", resizeHandler);
            document.addEventListener("mouseup", stopResize);
        });

        onWillUnmount(() => {
            document.removeEventListener("mousemove", resizeHandler);
            document.removeEventListener("mouseup", stopResize);
        });

        const resizeHandler = (e) => {
            if (!isResizing) return;
            let newWidth = e.clientX;
            if (newWidth < 200) newWidth = 200;
            if (newWidth > 600) newWidth = 600;
            sidebar.style.width = newWidth + "px";
        };

        const stopResize = () => {
            isResizing = false;
            document.body.style.cursor = "default";
        };
    }

    toggleNode(id){
        if(this.state.expandedNodes.has(id)){
            this.state.expandedNodes.delete(id);
        }else{
            this.state.expandedNodes.add(id);

        }
    }

    isExpanded(id){
        return this.state.expandedNodes.has(id);
    }

    async ViewEmployeeTree(employee_id){
        const tree = await rpc("/org-chart/employee-tree", { employee_id: employee_id});
        this.state.tree = { ...tree };
    }
}

export class HrJobOrgChartOwl extends Component {
    static template = "sv_hr_org_chart.HrJobOrgChartOwlSidebar";
    static components = { OrgChartJobRenderer };
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        updateActionState: { type: Function, optional: true },
        className: { type: String, optional: true },
        globalState: { type: Object, optional: true },
    };
    setup() {
        this.state = useState({
            departments: [],
            groups: [],
            tree: null,
            expandedNodesdepartments: new Set(),
            expandedNodesgroups: new Set(),
        });

        this.colors = {
            0: "#3f3f3f",   // No color (trắng)
            1: "#FF0000",   // Red
            2: "#FFA500",   // Orange
            3: "#FFFF00",   // Yellow
            4: "#00FFFF",   // Cyan
            5: "#800080",   // Purple
            6: "#FFEBCD",   // Almond
            7: "#008080",   // Teal
            8: "#0000FF",   // Blue
            9: "#E30B5D",   // Raspberry
            10: "#008000",  // Green
            11: "#EE82EE",  // Violet
        };

        onWillStart(async () => {
            const departments = await rpc("/org-chart/department-jobs");
            this.state.departments = departments;
        });

        onWillStart(async () => {
            const groups = await rpc("/org-chart/group-jobs");
            this.state.groups = groups;
        });

        // --- Sidebar resizer ---
        let isResizing = false;
        let sidebar, resizer;

        onMounted(() => {
            sidebar = document.getElementById("sidebar");
            resizer = document.getElementById("resizer");

            if (resizer) {
                resizer.addEventListener("mousedown", (e) => {
                    isResizing = true;
                    document.body.style.cursor = "col-resize";
                });
            }

            document.addEventListener("mousemove", resizeHandler);
            document.addEventListener("mouseup", stopResize);
        });

        onWillUnmount(() => {
            document.removeEventListener("mousemove", resizeHandler);
            document.removeEventListener("mouseup", stopResize);
        });

        const resizeHandler = (e) => {
            if (!isResizing) return;
            let newWidth = e.clientX;
            if (newWidth < 200) newWidth = 200;
            if (newWidth > 600) newWidth = 600;
            sidebar.style.width = newWidth + "px";
        };

        const stopResize = () => {
            isResizing = false;
            document.body.style.cursor = "default";
        };
    }

    toggleNodedepartment(id){
        if(this.state.expandedNodesdepartments.has(id)){
            this.state.expandedNodesdepartments.delete(id);
        }else{
            this.state.expandedNodesdepartments.add(id);

        }
    }

    isExpandeddepartment(id){
        return this.state.expandedNodesdepartments.has(id);
    }

    toggleNodedegroup(id){
        if(this.state.expandedNodesgroups.has(id)){
            this.state.expandedNodesgroups.delete(id);
        }else{
            this.state.expandedNodesgroups.add(id);

        }
    }

    isExpandedgroup(id){
        return this.state.expandedNodesgroups.has(id);
    }

    async ViewJobTree(job_id){
        const tree = await rpc("/org-chart/job-tree", { job_id: job_id});
        console.log(tree);
        this.state.tree = { ...tree };
    }
}
