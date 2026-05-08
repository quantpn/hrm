/** @odoo-module */

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";
import { onWillStart, useState, onWillUpdateProps, Component } from "@odoo/owl";

export class DepartmentGroups extends Component {
    static template = "hr.DepartmentGroups";
    static props = {
        ...standardWidgetProps,
    };

    setup() {
        super.setup();
        this.action = useService("action");
        this.orm = useService("orm");

        this.state = useState({
            department: null,
            groups_of_department: [],
        });

        onWillStart(async () => {
            await this.fetchGroups(this.props.record.resId);
        });

        onWillUpdateProps(async (nextProps) => {
            await this.fetchGroups(nextProps.record.resId);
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

    async fetchGroups(departmentId) {
        const groups = await this.orm.call("hr.department", "get_groups_by_department", [departmentId]);
        this.state.groups_of_department = groups;
    }

    async openDepartmentEmployees(departmentId) {
        const dialogAction = await this.orm.call(
            this.props.record.resModel,
            "action_employee_from_department",
            [departmentId],
            {}
        );
        this.action.doAction(dialogAction);
    }

    async openGroupEmployees(groupId) {
    const dialogAction = await this.orm.call(
        "sv.employee.group",
        "action_employee_from_group",
        [groupId],
        {}
    );
    this.action.doAction(dialogAction);
}

}

export const departmentGroups = {
    component: DepartmentGroups,
};

registry.category("view_widgets").add("department_groups_widget", departmentGroups);
