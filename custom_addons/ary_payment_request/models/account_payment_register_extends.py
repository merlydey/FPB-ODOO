from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.models import BaseModel


class AccountPaymentRegisterExtends(models.TransientModel):
    _inherit = 'account.payment.register'

    payment_request_id = fields.Many2one('payment.request', string='Payment Request', store=True)
    payment_method = fields.Char('Payment Method')
    journal_ids = fields.One2many(related='journal_id.activity_ids', string='Journal Ids')
    x_payment_proof_number = fields.Char('Payment Proof Number')
    due_date = fields.Date(related='payment_request_id.payment_date', string='Due Date')

    @api.model
    def default_get(self, fields_list):
        # OVERRIDE
        res = BaseModel.default_get(self, fields_list)

        if 'line_ids' in fields_list and 'line_ids' not in res:
            if self._context.get('active_model') == 'account.move':
                lines = self.env['account.move'].browse(self._context.get('active_ids', [])).line_ids
            elif self._context.get('active_model') == 'account.move.line':
                lines = self.env['account.move.line'].browse(self._context.get('active_ids', []))
            elif self._context.get('active_model') == 'payment.request':
                payment_request = self.env['payment.request'].browse(self._context.get('active_ids', []))
                res['payment_request_id'] = payment_request
                lines = []

                for request_line in payment_request.payment_request_line:
                    lines.append(request_line.vendor_bill_id.line_ids)

                if payment_request.payment_type == "1" or payment_request.payment_type == "3":
                    res['payment_method'] = "bank"
                else:
                    res['payment_method'] = "cash"
            else:
                raise UserError(_(
                    "The register payment wizard should only be called on account.move or account.move.line records."
                ))
            # Keep lines having a residual amount to pay.
            available_lines = self.env['account.move.line']
            for line in lines:
                for x in line:
                    if x.move_id.state != 'posted':
                        raise UserError(_("You can only register payment for posted journal entries."))

                    if x.account_internal_type not in ('receivable', 'payable'):
                        continue
                    if x.currency_id:
                        if x.currency_id.is_zero(x.amount_residual_currency):
                            continue
                    else:
                        if x.company_currency_id.is_zero(x.amount_residual):
                            continue
                    available_lines |= x

            # Check.
            if not available_lines:
                raise UserError(_(
                    "You can't register a payment because there is nothing left to pay on the selected journal items."))

            for x in lines:
                if len(x.company_id) > 1:
                    raise UserError(_("You can't create payments for entries belonging to different companies."))

            if len(set(available_lines.mapped('account_internal_type'))) > 1:
                raise UserError(
                    _("You can't register payments for journal items being either all inbound, either all outbound."))

            res['line_ids'] = [(6, 0, available_lines.ids)]

        return res

    @api.depends('company_id', 'source_currency_id')
    def _compute_journal_id(self):
        for wizard in self:
            if wizard.payment_method:
                wizard.journal_ids = self.env['account.journal'].search([('type', '=', self.payment_method)]).ids
                wizard.journal_id = self.env['account.journal'].search([('type', '=', self.payment_method)], limit=1)
            else:
                wizard.journal_ids = self.env['account.journal'].search([('type', 'in', ('bank', 'cash'))]).ids
                wizard.journal_id = self.env['account.journal'].search([('type', 'in', ('bank', 'cash'))], limit=1)

    @api.depends('journal_id')
    def _compute_currency_id(self):
        for wizard in self:
            wizard.currency_id = wizard.journal_id.currency_id or wizard.source_currency_id or wizard.company_id.currency_id

            if wizard.payment_method:
                wizard.journal_ids = self.env['account.journal'].search([('type', '=', self.payment_method)]).ids
            else:
                wizard.journal_ids = self.env['account.journal'].search([('type', 'in', ('bank', 'cash'))]).ids

    @api.depends('payment_type',
                 'journal_id.inbound_payment_method_ids',
                 'journal_id.outbound_payment_method_ids')
    def _compute_payment_method_fields(self):
        for wizard in self:
            if wizard.payment_type == 'inbound':
                wizard.available_payment_method_ids = wizard.journal_id.inbound_payment_method_ids
            else:
                wizard.available_payment_method_ids = wizard.journal_id.outbound_payment_method_ids

            wizard.hide_payment_method = len(wizard.available_payment_method_ids) == 1 and wizard.available_payment_method_ids.code == 'manual'

            if wizard.payment_method:
                wizard.journal_ids = self.env['account.journal'].search([('type', '=', self.payment_method)]).ids
            else:
                wizard.journal_ids = self.env['account.journal'].search([('type', 'in', ('bank', 'cash'))]).ids

    @api.depends('payment_type',
                 'journal_id.inbound_payment_method_ids',
                 'journal_id.outbound_payment_method_ids')
    def _compute_payment_method_id(self):
        for wizard in self:
            if wizard.payment_type == 'inbound':
                available_payment_methods = wizard.journal_id.inbound_payment_method_ids
            else:
                available_payment_methods = wizard.journal_id.outbound_payment_method_ids

            # Select the first available one by default.
            if available_payment_methods:
                wizard.payment_method_id = available_payment_methods[0]._origin
            else:
                wizard.payment_method_id = False

            if wizard.payment_method:
                wizard.journal_ids = self.env['account.journal'].search([('type', '=', self.payment_method)]).ids
            else:
                wizard.journal_ids = self.env['account.journal'].search([('type', 'in', ('bank', 'cash'))]).ids
    
    @api.onchange('amount', 'source_amount', 'source_amount_currency')
    def onchange_amount(self):
        for record in self:
            if record.payment_request_id:
                record.partner_bank_id = record.payment_request_id.vendor_acc_bank_id.id
                record.payment_date = record.payment_request_id.payment_date

    @api.depends('source_amount', 'source_amount_currency', 'source_currency_id', 'company_id', 'currency_id',
                 'payment_date')
    def _compute_amount(self):
        for wizard in self:
            if wizard.source_currency_id == wizard.currency_id:
                # Same currency.
                wizard.amount = wizard.source_amount_currency
            elif wizard.currency_id == wizard.company_id.currency_id:
                # Payment expressed on the company's currency.
                wizard.amount = wizard.source_amount
            else:
                # Foreign currency on payment different than the one set on the journal entries.
                amount_payment_currency = wizard.company_id.currency_id._convert(wizard.source_amount,
                                                                                 wizard.currency_id, wizard.company_id,
                                                                                 wizard.payment_date)
                wizard.amount = amount_payment_currency

            if wizard.payment_request_id:
                wizard.amount = wizard.payment_request_id.amount

    def action_create_payments(self):
        payments = self._create_payments()
        payment_request = self.payment_request_id
        payment_request.state = "4"
        payments.move_id.payment_request_id = payment_request.id
        payments.x_payment_proof_number = self.x_payment_proof_number
        payments.x_payment_request_number = self.payment_request_id.name

        if self._context.get('dont_redirect_to_payments'):
            return True

        action = {
            'name': _('Payments'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
            'context': {'create': False},
        }
        if len(payments) == 1:
            action.update({
                'view_mode': 'form',
                'res_id': payments.id,
            })
        else:
            action.update({
                'view_mode': 'tree,form',
                'domain': [('id', 'in', payments.ids)],
            })
        return action