from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from datetime import datetime, time


class PaymentRequest(models.Model):
    _name = 'payment.request'
    _description = 'Payment Request'
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin']

    name = fields.Char('Payment Request Number', index=True, required=True, copy=False, default='New')
    date = fields.Date('Date', default=fields.Date.today())
    payment_date = fields.Date('Payment Date', default=fields.Date.today())
    amount = fields.Float('Nominal')
    counted = fields.Char('Terbilang', compute='compute_counted', store=True)
    remaining_payment = fields.Float('Remaining Payment', compute='compute_counted', store=True)
    payment_for = fields.Text('Payment For')
    source_document_number = fields.Char('Source Document')
    source_document_date = fields.Date('Source Document Date')
    purchase_order_number = fields.Char('Purchase Order')
    purchase_order_date = fields.Char('Purchase Order Date')
    picking_ids = fields.Many2many('stock.picking', string='Pickings', tracking=True)
    picking_number = fields.Char('Picking Number')
    picking_date = fields.Date('Picking Date')
    picking_date_information = fields.Char('Picking Date Information')
    partner_id = fields.Many2one('res.partner', string='Vendor Id')
    vendor_name = fields.Char('Vendor', compute='compute_vendor', store=True)
    vendor_address = fields.Text('Vendor Address', compute='compute_vendor', store=True)
    vendor_acc_bank_id = fields.Many2one('res.partner.bank', string="Bank")
    vendor_account_bank = fields.Char('Rek Bank')
    vendor_bank_name = fields.Char('Bank Name')
    vendor_bank_branch_name = fields.Char('Branch')
    vendor_account_holder_name = fields.Char('Account Holder Name')
    acc_bank = fields.One2many(related='partner_id.bank_ids')
    cost_center = fields.Char('Cost Center')
    other_information = fields.Text('Other Information')
    amount_source_document = fields.Float('Amount')
    payment_type = fields.Selection([
        ('1', 'Transfer'),
        ('2', 'Cash'),
        ('3', 'Cek/Giro')
    ], string='Payment Type', index=True, copy=False, default='1', tracking=True)
    state = fields.Selection([
        ('0', 'Draft'),
        ('1', 'Sent'),
        ('2', 'Confirm'),
        ('3', 'Approved'),
        ('4', 'Paid'),
        ('-1', 'Cancelled')
    ], string='Status', readonly=True, index=True, copy=False, default='0', tracking=True)
    is_paid = fields.Boolean('Is Paid?', default=False)
    account_move_count = fields.Integer(compute='_compute_account_move_counted')
    account_payment_count = fields.Integer(compute='_compute_account_move_counted')
    is_bill = fields.Boolean('Is Bill', default=True)
    payment_request_type = fields.Selection(
        string='Requst Type',
        selection=[
            ('non_vendor_bill', 'Non Vendor Bill'),
            ('vendor_bill', 'Vendor Bill')
        ], required=False, default='non_vendor_bill')
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company.id,
    )
    payment_request_line = fields.One2many(
        comodel_name='payment.request.line',
        inverse_name='payment_request_id',
        string='Vendor Bills Line',
        required=False
    )
    detail = fields.Text('Detail')

    def _compute_account_move_counted(self):
        for record in self:
            record.account_move_count = record.env['account.move'].search_count(
                [('payment_request_id', '=', record.id)])
            record.account_payment_count = record.env['account.payment'].search_count(
                [('x_payment_request_number', '=', record.name)])

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            seq_date = None
            if 'date' in vals:
                seq_date = fields.Datetime.context_timestamp(self, fields.Datetime.to_datetime(vals['date']))
            vals['name'] = self.env['ir.sequence'].next_by_code('payment.request', sequence_date=seq_date) or '/'
            vals['state'] = "1"
        return super(PaymentRequest, self).create(vals)

    @api.depends('amount')
    def compute_counted(self):
        for rec in self:
            blng = self.Terbilang(rec.amount)
            rp = " Rupiah"

            if blng == " ":
                blng = "Nol"

            rec.counted = str(blng + rp)

    @api.onchange('amount', 'amount_source_document')
    def amount_payment(self):
        self.remaining_payment = self.amount_source_document - self.amount

        if self.remaining_payment < 0:
            self.remaining_payment = 0
            self.amount = self.amount_source_document

    def Terbilang(self, bil):
        angka = ("", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh",
                 "Delapan", "Sembilan", "Sepuluh", "Sebelas")
        Hasil = " "
        n = int(bil)
        if n >= 0 and n <= 11:
            Hasil = Hasil + angka[n]
        elif n < 20:
            Hasil = self.Terbilang(n % 10) + " belas"
        elif n < 100:
            Hasil = self.Terbilang(n / 10) + " Puluh" + self.Terbilang(n % 10)
        elif n < 200:
            Hasil = "Seratus" + self.Terbilang(n - 100)
        elif n < 1000:
            Hasil = self.Terbilang(n / 100) + " Ratus" + self.Terbilang(n % 100)
        elif n < 2000:
            Hasil = "Seribu" + self.Terbilang(n - 1000)
        elif n < 1000000:
            Hasil = self.Terbilang(n / 1000) + " Ribu" + self.Terbilang(n % 1000)
        elif n < 1000000000:
            Hasil = self.Terbilang(n / 1000000) + " Juta" + self.Terbilang(n % 1000000)
        else:
            Hasil = self.Terbilang(n / 1000000000) + " Milyar" + self.Terbilang(n % 1000000000)
        return Hasil

    @api.depends('partner_id')
    def compute_vendor(self):
        self.vendor_name = self.partner_id.name
        self.vendor_address = self.partner_id.street if self.partner_id.street else "-" + self.partner_id.street2 if self.partner_id.street2 else "" + self.partner_id.city if self.partner_id.city else ""

    @api.onchange('payment_type', 'vendor_acc_bank_id')
    def onchange_payment_type(self):
        for record in self:
            if record.payment_type != "1":
                record.vendor_account_bank = False
                record.vendor_bank_name = False
                record.vendor_account_holder_name = False
                record.vendor_bank_branch_name = False
            else:
                record.vendor_account_bank = record.vendor_acc_bank_id.acc_number
                record.vendor_bank_name = record.vendor_acc_bank_id.bank_name
                record.vendor_account_holder_name = record.vendor_acc_bank_id.acc_holder_name
                record.vendor_bank_branch_name = record.vendor_acc_bank_id.cabang

    def button_confirm(self):
        for record in self:
            if record.amount == 0:
                raise ValidationError(_("Nominal must be greater than zero"))

            record.state = '2'

    def button_cancel(self):
        for record in self:
            record.state = '-1'

            for line in record.payment_request_line:
                bill = self.env['account.move'].sudo().search([('id', '=', line.vendor_bill_id.id)])

                if bill:
                    bill.is_payment_request_done = False

    def button_approve(self):
        for record in self:
            record.state = '3'

    def action_register_payment(self):
        if self.payment_request_type == 'vendor_bill':
            return {
                'name': _('Register Payment'),
                'res_model': 'account.payment.register',
                'view_mode': 'form',
                'context': {
                    'active_model': 'payment.request',
                    'active_ids': self.id,
                },
                'target': 'new',
                'type': 'ir.actions.act_window',
            }
        else:
            journal_id = False

            if self.payment_type == "2":
                journal_id = self.env['account.journal'].search([('type', '=', 'cash')], limit=1)
            else:
                journal_id = self.env['account.journal'].search([('type', '=', 'bank')], limit=1)

            payment = self.env['account.payment'].create({
                'payment_type': "outbound",
                'partner_type': "supplier",
                'partner_id': self.partner_id.id or False,
                'amount': self.amount,
                'cheque_reference': self.name,
                'journal_id': journal_id.id,
                'x_payment_request_number': self.name,
                'ref': self.payment_for
            })

            result = self.env['ir.actions.act_window']._for_xml_id('account.action_account_payments_payable')
            res = self.env.ref('account.view_account_payment_form', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = payment.id
            return result

    def action_payment(self):
        return {
            'name': _('Register Payment'),
            'res_model': 'account.payment.register.non.bill',
            'view_mode': 'form',
            'context': {
                'active_model': 'payment.request',
                'active_ids': self.id,
            },
            'target': 'new',
            'type': 'ir.actions.act_window',
        }

    def action_view_account_move(self):
        result = self.env["ir.actions.actions"]._for_xml_id('account.action_move_line_form')

        account_move = self.env['account.move'].search(
            [('payment_request_id', '=', self.id), ('state', 'not in', ('1', '0'))])
        # choose the view_mode accordingly
        if not account_move or len(account_move) > 1:
            result['domain'] = "[('id','in',%s)]" % (account_move.ids)
        elif len(account_move) == 1:
            res = self.env.ref('account.view_move_form', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = account_move.id
        return result

    def action_view_account_payment(self):
        result = self.env["ir.actions.actions"]._for_xml_id('account.action_account_payments_payable')

        account_payment = self.env['account.payment'].search(
            [('x_payment_request_number', '=', self.name), ('state', 'not in', ('1', '0'))])
        # choose the view_mode accordingly
        if not account_payment or len(account_payment) > 1:
            result['domain'] = "[('id','in',%s)]" % (account_payment.ids)
        elif len(account_payment) == 1:
            res = self.env.ref('account.view_account_payment_form', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = account_payment.id
        return result

    @api.onchange('payment_request_line')
    def onchange_line(self):
        for record in self:
            if record.payment_request_line:
                total_bill = .0
                total_payment = .0

                for line in record.payment_request_line:
                    total_bill += line.amount_bill
                    total_payment += line.payment

                record.amount_source_document = total_bill
                record.amount = total_payment


class PaymentRequestLine(models.Model):
    _name = 'payment.request.line'

    payment_request_id = fields.Many2one('payment.request', 'Payment Request')
    currency_id = fields.Many2one('res.currency', string='Currency',
                                  readonly=True,
                                  default=lambda self: self.env.company.currency_id.id)
    vendor_bill_id = fields.Many2one('account.move', 'Vendor Bill')
    invoice_date = fields.Date(related='vendor_bill_id.invoice_date', string='Bill Date')
    due_date = fields.Date(related='vendor_bill_id.invoice_date_due', string='Due Date')
    amount_bill = fields.Monetary(string='Amount')
    payment = fields.Float(string='Payment')
    remaining_payment = fields.Float(string='Remaining Payment')
    state = fields.Selection(related='payment_request_id.state')
    partner_id = fields.Many2one(related='payment_request_id.partner_id')
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company.id,
    )

    @api.onchange('vendor_bill_id')
    def onchange_amount_bill(self):
        for record in self:
            record.amount_bill = record.vendor_bill_id.amount_residual

    @api.onchange('amount_bill', 'payment')
    def onchange_remaining_payment(self):
        for record in self:
            record.remaining_payment = record.amount_bill - record.payment

            if record.payment < 0:
                record.payment = 0

            if record.remaining_payment < 0:
                record.remaining_payment = 0
                record.payment = record.amount_bill

    def full_payment(self):
        for record in self:
            record.payment = record.amount_bill
            record.remaining_payment = record.amount_bill - record.payment

            total_payment = 0

            for line in record.payment_request_id.payment_request_line:
                total_payment += line.payment

            record.payment_request_id.amount = total_payment
            record.payment_request_id.remaining_payment = record.payment_request_id.amount_source_document - total_payment