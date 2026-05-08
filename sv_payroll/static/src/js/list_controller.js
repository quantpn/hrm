/** @odoo-module */

import {ListController} from "@web/views/list/list_controller";
import {registry} from '@web/core/registry';
import {listView} from '@web/views/list/list_view';
import {ConfirmationDialog} from "@web/core/confirmation_dialog/confirmation_dialog";
import {_t} from "@web/core/l10n/translation";
import {useService} from "@web/core/utils/hooks";
import {FormViewDialog} from "@web/views/view_dialogs/form_view_dialog";


export class OdooOWLListController extends ListController {
    setup() {
        super.setup();
        this.notification = useService("notification");
        this.dialogService = useService("dialog");
        this.dialog = useService("dialog");
        this.orm = useService("orm");
        this.action = useService("action");
    }

    async onTagClick() {
        const model = this.props.resModel;

        const dialog = await this.dialog.add(FormViewDialog, {
            title: "Month for Salary Calculation",
            resModel: "wizard.for.choose.month",
            onRecordSaved: async (record) => {
                try {
                    const action = await this.orm.call(
                        "wizard.for.choose.month",
                        "action_confirm",
                        [record.resId],
                        {model}
                    );

                    this.action.doAction({
                        type: "ir.actions.act_window_close",
                    });
                    await this.model.load();
                    this.render(true);

                    this.notification.add(_t("Data pulled successfully!"), {
                        type: "success",
                    });
                } catch (error) {
                    this.env.services.notification.add("Error occurred!", {type: "danger"});
                    console.error("Error calling action_confirm:", error);
                }
            },
        });
    }
}


const viewRegistry = registry.category("views");
export const OWLListController = {
    ...listView,
    Controller: OdooOWLListController,
};
viewRegistry.add("sv_list_controller", OWLListController);