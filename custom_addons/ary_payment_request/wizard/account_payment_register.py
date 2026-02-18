# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.models import BaseModel


class AccountPaymentRegister(models.TransientModel):
    _name = 'account.payment.register.non.bill'
    _description = 'Register Payment'

    payment_date = fields.Date(string="Payment Date", default=fields.Date.context_today)
    amount = fields.Float('Amount')
    communication = fields.Char(string="Memo")
    journal_id = fields.Many2one('account.journal', domain="[('type', 'in', ('bank', 'cash'))]")
    partner_bank_id = fields.Many2one(comodel_name='res.partner.bank', string="Recipient Bank Account")
    partner_id = fields.Many2one('res.partner', string="Customer/Vendor")
    payment_request_id = fields.Many2one('payment.request', string='Payment Request', store=True)
    payment_method = fields.Char('Payment Method')
    journal_ids = fields.Many2many('account.journal', string='Journal Ids')
    x_payment_proof_number = fields.Char('Payment Proof Number')
    due_date = fields.Date(string='Due Date')

    @api.model
    def default_get(self, fields_list):
        res = BaseModel.default_get(self, fields_list)

        payment_request = self.env['payment.request'].browse(self._context.get('active_ids', []))
        res['payment_request_id'] = payment_request.id
        res['due_date'] = payment_request.payment_date
        res['communication'] = payment_request.name
        res['amount'] = payment_request.amount
        res['partner_id'] = payment_request.partner_id

        if payment_request.payment_type == "1" or payment_request.payment_type == "3":
            res['payment_method'] = "bank"
        else:
            res['payment_method'] = "cash"

        res['journal_ids'] = self.env['account.journal'].search([('type', '=', res['payment_method'])]).ids
        res['journal_id'] = self.env['account.journal'].search([('type', '=', res['payment_method'])], limit=1)

        return res

    def action_create_payments(self):
        payment = self.env['account.payment'].create({
            'payment_type': "outbound",
            'partner_type': "supplier",
            'partner_id': self.partner_id.id,
            'amount': self.amount,
            'ref': self.communication,
            'journal_id': self.journal_id.id,
            'partner_bank_id': self.partner_bank_id.id,
            'x_payment_request_number': self.payment_request_id.name
        })

        action = {
            'name': _('Payments'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
            'view_mode': 'form',
            'res_id': payment.id,
        }

        return action
