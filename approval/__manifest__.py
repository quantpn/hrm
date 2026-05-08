# FIXME: upgrade code to v18, so replace installable to True
{
    "name": "Dynamic Approval",
    "summary": "Dynamic Approval",
    "description": "Dynamic Approval",
    "category": "base",
    'version': '19.0.1.0.0',
    'application': False,
    'license': 'AGPL-3',
    "depends": [
        'hr',
        'sale',
    ],
    "data": [
        'security/ir.model.access.csv',
        'views/ir_model.xml',
        'views/approval_stage_views.xml',
        'views/approval_template_views.xml',
        'views/approval_stage_group_views.xml',
        'views/approval_template_group_views.xml',
        'wizard/approval_replace.xml',
        'wizard/approval_reject_wizard.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
        ],
    },
    'installable': True,
}
