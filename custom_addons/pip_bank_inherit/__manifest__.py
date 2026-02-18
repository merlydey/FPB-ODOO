# -*- coding: utf-8 -*-
{
    'name': "PiP Bank Inherit",

    'summary': """
        Inherit master data bank""",

    'description': """
        :)
    """,

    'author': "PiP - IT",
    'website': "http://www.pancabudi.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/14.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'account'],

    # always loaded
    'data': [
        # 'security/ir.model.access.csv',
        'views/res_bank_view.xml',
        'views/templates.xml',
        'views/res_partner_view.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}
