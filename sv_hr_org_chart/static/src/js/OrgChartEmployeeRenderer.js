import { Component, useState } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";

export class OrgChartEmployeeRenderer extends Component {
    static template = "sv_hr_org_chart.OrgChartEmployeeRendererTemplate";
    static props = { node: Object };

    setup() {
        this.state = useState({
            expandedNodes: new Set(),
        });

        // Lấy service để mở form / list view
        this.actionService = useService("action");
    }

    toggleNode(id) {
        if (this.state.expandedNodes.has(id)) {
            this.state.expandedNodes.delete(id);
        } else {
            this.state.expandedNodes.add(id);
        }
    }

    isExpanded(id) {
        return this.state.expandedNodes.has(id);
    }

    async viewDetail(id, type) {
        const action = await rpc("/org-chart/view-detail", {
            id_node: id,
            type_node: type,
        });

        if (action && !action.error) {
            this.actionService.doAction(action);
        } else if (action?.error) {
            console.warn("View detail error:", action.error);
        }
    }
}
