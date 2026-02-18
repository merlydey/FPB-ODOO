# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
    'name': 'Purchase Extends',
    'version': '1.2',
    'category': 'Inventory/Purchase Extends',
    'sequence': 36,
    'summary': 'Purchase orders, tenders and agreements',
    'description': "",
    'website': 'https://www.odoo.com/page/purchase',
    'depends': ['base', 'purchase', 'web', 'stock', 'jasper_reports', 'ary_payment_request',],
    'data': [
        'security/res_groups.xml',
        'security/ir.model.access.csv',
        'data/purchase_data_extends.xml',
        'data/purchase_data_inventory_extends.xml',
        'views/purchase_order_template_extends.xml',
        'views/purchase_views_contra_fpb.xml',
        'views/purchase_views_extends.xml',
        'views/purchase_bill_extends.xml',
        'views/product_supplier_inherit.xml',
        'views/purchase_order_fpb_config.xml',
        'report/purchase_reports.xml',
        'report/contra_report.xml',
        'report/report_contra_fpb.xml',
        'report/report_purchase_order_revision.xml',
        'report/stock_reports.xml',
        'report/jasper_report_purchase_fpb.xml',
        'static/src/xml/purchase_sync_fpb.xml',
        'security/category_security.xml',
        'security/fpb_security.xml',
        'views/res_user_view.xml',
        'security/fpb_full_security.xml',
        'wizard/purchase_detail_wizard.xml'
    ],
    'qweb': [
        'static/src/xml/purchase_button_extends.xml'
    ],
    'demo': [
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'LGPL-3',
}
