{
    'name': 'Savani Contract',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Contracts',
    'sequence': 100,
    'summary': '',
    'website': '',
    'depends': [
        'report_py3o',
        'hr',
        'sv_hr',
        # 'sv_hr_holidays',
    ],
    'data': [
        'security/ir.model.access.csv',
        # 'data/email_template.xml',
        # 'data/cron_job.xml',
        'report/action_report.xml',
        'report/report_templates.xml',
        'report/trial_contract_templates.xml',
        'views/hr_version.xml',
        'views/hr_contract_type_view.xml',
        'wizard/send_work_contract_view.xml',
        'wizard/contact_official_draft.xml',
        'wizard/contract_termination.xml',
        'views/company_union_view.xml',
        'views/contract_addendum.xml',
        'views/company_branch_config_view.xml',
        'views/menu.xml',
    ],

    'assets': {
        'web.report_assets_common': [
            'sv_hr_contract/static/src/css/*.css',
        ]
    },
    'installable': True,
    'license': 'LGPL-3',
}
