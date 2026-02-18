from odoo import fields, models, api
import urllib.parse


class PurchaseDetailWizard(models.TransientModel):
    _name = 'purchase.detail.wizard'
    _description = 'Wizard for view report Purchase Detail'

    fpb_id = fields.Many2one(comodel_name='purchase.order.fpb', string='FPB')
    filename = fields.Char('Filename')
    category = fields.Many2many('purchase.order.category.fpb', string='Category')
    is_all_category = fields.Boolean('All Category?')
    is_all = fields.Boolean('All Data?')
    start = fields.Date('From')
    end = fields.Date('To')
    company_id = fields.Many2one('res.company', 'Company', index=True,
                                 default=lambda self: self.env.company.id)

    def get_excel_report_purchase_detail(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase/detail/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }

    def get_excel_report_purchase_yearly(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase/yearly/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }

    def get_excel_report_tracking(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase/tracking/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }

    def get_excel_report_tracking_payment(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase/tracking/payment/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }

    def get_excel_report_tracking_payment2(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase/tracking/payment2/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }


    def get_excel_report_invoice_detail(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/invoice/detail/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }

    def get_excel_report_payment_detail(self):
        query = dict()
        if self.start:
            query['start'] = self.start
        if self.end:
            query['end'] = self.end
        if self.category:
            query['category'] = self.category.ids

        return {
            'type': 'ir.actions.act_url',
            'url': '/payment/detail/report/%s?%s' % (self.env.company.id, urllib.parse.urlencode(query)),
            'target': 'new',
        }