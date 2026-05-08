/** @odoo-module */

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { onWillStart, useState, onWillUpdateProps, Component } from "@odoo/owl";

export class DivisionDepartments extends Component {
    static template = "hr.DivisionDepartments";
    static props = {
        ...standardWidgetProps,
    };

    setup() {
        super.setup();
        this.action = useService("action");
        this.orm = useService("orm");

        this.state = useState({
            division: null,
            departments_of_division: [],
        });

        onWillStart(async () => {
            await this.fetchDepartments(this.props.record.resId);
        });

        onWillUpdateProps(async (nextProps) => {
            await this.fetchDepartments(nextProps.record.resId);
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
    }

    async fetchDepartments(divisionId) {
        const departments = await this.orm.call("sv.division", "get_departments_by_division", [divisionId]);
        this.state.departments_of_division = departments;
    }

    async openDivisionEmployees(divisionId) {
        const dialogAction = await this.orm.call(
            this.props.record.resModel,
            "action_employee_from_division",
            [divisionId],
            {}
        );
        this.action.doAction(dialogAction);
    }

    async openDepartmentEmployees(departmentId) {
        const dialogAction = await this.orm.call(
            "hr.department",
            "action_employee_from_department",
            [departmentId],
            {}
        );
        this.action.doAction(dialogAction);
    }

}

export const divisionDepartments = {
    component: DivisionDepartments,
};

registry.category("view_widgets").add("division_departments_widget", divisionDepartments);
