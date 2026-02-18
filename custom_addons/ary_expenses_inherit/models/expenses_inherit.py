from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.models import BaseModel


class ExpenseInherit(models.Model):
    _inherit = 'hr.expense.sheet'

    x_request_payment_count = fields.Integer(compute="_compute_request_payment", string='Request Payment Count', copy=False, default=0)

    def _compute_request_payment(self):
        for record in self:
            record.x_request_payment_count = record.env['payment.request'].search_count(
                [('source_document_number', '=', record.name), ('state', 'not in', ('1', '0'))])

    def action_payment_request(self):
        received_total = self.total_amount
        obj = self.env['payment.request'].create({
            'source_document_number': self.account_move_id.name,
            'source_document_date': self.accounting_date,
            'state': '1',
            'amount_source_document': received_total,
            'payment_date': self.accounting_date,
        })

        result = self.env['ir.actions.act_window']._for_xml_id('ary_payment_request.payment_request_action')

        if len(obj) > 1:
            result['domain'] = [('id', '=', obj.id)]
        elif len(obj) == 1:
            res = self.env.ref('ary_payment_request.payment_request_form_view', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if
                                               view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = obj.id
        else:
            result = {'type': 'ir.actions.act_window_close'}

        return result

    def action_view_payment_request(self):
        result = self.env["ir.actions.actions"]._for_xml_id('ary_payment_request.payment_request_action')

        payment_request = self.env['payment.request'].search([('source_document_number', '=', self.name), ('state', 'not in', ('1', '0'))])
        # choose the view_mode accordingly
        if not payment_request or len(payment_request) > 1:
            result['domain'] = "[('id','in',%s)]" % (payment_request.ids)
        elif len(payment_request) == 1:
            res = self.env.ref('ary_payment_request.payment_request_form_view', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = payment_request.id
        return result