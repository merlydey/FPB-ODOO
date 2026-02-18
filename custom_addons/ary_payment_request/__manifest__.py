# -*- coding: utf-8 -*-
{
    'name': "Payment Request",

    'summary': "Payment Request for create your Payment",

    'description': "",

    'author': "My Company",
    'website': "http://www.yourcompany.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/14.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Accounting',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'base_accounting_kit', 'account', 'stock', 'pip_bank_inherit'],

    # always loaded
    'data': [
        'security/payment_request_group_users.xml',
        'security/ir.model.access.csv',
        'security/record_rule.xml',
        'views/payment_request.xml',
        'views/account_payment_register_extends.xml',
        'views/account_payment_extends.xml',
        # 'report/payment_request_jasper_report.xml',
        'report/payment_request_report.xml',
        'wizard/account_payment_register_views.xml',
        'data/payment_request_data.xml'
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'LGPL-3',
}
