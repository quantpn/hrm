{
    'name': 'Savani Holidays',
    'version': '18.0.1.0.0',
    'category': 'HR Holidays',
    'sequence': 100,
    'summary': '',
    'website': '',
    'depends': [
        'approval',
        'hr_holidays',
        'sv_hr',
        'sv_hr_custom',
        'sv_hr_contract'
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'data/cron_job.xml',
        'wizard/hr_leave_reason.xml',
        'wizard/hr_leave_clear_wizard.xml',
        'views/hr_leave_view.xml',
        'views/hr_employee_view.xml',
        'views/hr_leave_accrual_view.xml',
        'views/hr_leave_type_view.xml',
        'views/hr_leave_allocation.xml',

    ],
    'installable': False,
    'license': 'LGPL-3',
}
