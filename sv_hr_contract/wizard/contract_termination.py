from odoo import fields, models


class ContractTermination(models.TransientModel):
    _name = 'contract.termination'
    _description = 'Thanh lý hợp đồng'


    terminate_date = fields.Date('Ngày thanh lý')
    contract_id = fields.Many2one('hr.version', string='Hợp đồng thanh lý')

    def action_terminate_contract(self):
        self.contract_id.terminate_contract_date = self.terminate_date
        if self.terminate_date <= fields.Date.today():
            self.contract_id.employee_id.work_status = 'quited'
            self.contract_id.employee_id.parent_id = False
