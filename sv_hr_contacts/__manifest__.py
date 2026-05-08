# -*- coding: utf-8 -*-
{
    'name': "sv_hr_contacts",

    'summary': "",

    'description': """
Long description of module's purpose
    """,

    'author': "VDX",
    # 'website': "https://www.yourcompany.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Sales/CRM',
    'version': '19.0.1.0.0',

    # any module necessary for this one to work correctly
    'depends': ['base', 'contacts'],

    # always loaded
    'data': [

        'security/ir.model.access.csv',
        'views/res_country_district_view.xml',
        'views/res_country_ward_view.xml'
    ],
    # only loaded in demonstration mode
    'demo': [
    ],
}
