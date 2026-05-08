import { BinaryField } from "@web/views/fields/binary/binary_field";
import { registry } from "@web/core/registry";

export class BinaryFieldAttachment extends BinaryField {
    static template = "sv_hr.BinaryFieldAttachment";
}

registry.category("fields").add("binary_attachment", {
    ...BinaryField,
    component: BinaryFieldAttachment,
});
