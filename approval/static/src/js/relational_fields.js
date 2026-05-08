/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { Many2OneField, many2OneField } from "@web/views/fields/many2one/many2one_field";

patch(Many2OneField.prototype, {
    setup() {
//      editable_models : list model to only show create and edit
//      creatable_models: list model to only show quick create
        let editable_models = ['car.profile', 'res.car', 'stock.lot'];
        let creatable_models = ['car.license.plate','stock.lot', 'sale.contract'];
        //      if a modle in two list: action as base normally. show all create and edit and quick create
        if (editable_models.indexOf(this.relation) !== -1 && creatable_models.indexOf(this.relation) !== -1){
            return super.setup(...arguments);
        }
        //      if a model not in two list: disable all
        if (editable_models.indexOf(this.relation) === -1 && creatable_models.indexOf(this.relation) === -1) {
            this.props.canQuickCreate = false;
            this.props.canCreateEdit = false;
            this.canCreate = false;
        }
        //      only show create and edit
        if (editable_models.indexOf(this.relation) !== -1) {
            this.props.canQuickCreate = false;
        }
        //      only show quick create
        if (creatable_models.indexOf(this.relation) !== -1) {
            this.props.canCreateEdit = false;
        }
        return super.setup(...arguments);
    }
});

