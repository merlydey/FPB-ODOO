from odoo import fields, models, api, _
from odoo.exceptions import AccessError, UserError, ValidationError, Warning
from datetime import datetime, time
from odoo.tools.float_utils import float_is_zero
from itertools import groupby


class PurchaseOrderExtends(models.Model):
    _inherit = ['purchase.order']

    READONLY_STATES = {
        'purchase': [('readonly', True)],
        'done': [('readonly', True)],
        'cancel': [('readonly', True)],
    }

    partner_id = fields.Many2one('res.partner', string='Vendor', required=False, states=READONLY_STATES,
                                 change_default=True,
                                 tracking=True,
                                 domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
                                 help="You can find a vendor by its Name, TIN, Email or Internal Reference.")
    x_fpb_id = fields.Many2one('purchase.order.fpb', string='FPB Number', readonly=True, tracking=True)
    x_fpb_state = fields.Selection(related='x_fpb_id.state', store=True, readonly=False, string='FPB State')
    x_fpb_category = fields.Many2one(related='x_fpb_id.category', store=True, readonly=False, string='FPB Category')
    date_order = fields.Datetime('Order Deadline', required=True, states=READONLY_STATES, index=True, copy=False,
                                 default=fields.Date.context_today,
                                 help="Depicts the date within which the Quotation should be confirmed and converted into a purchase order.")
    date_planned = fields.Datetime(
        string='Receipt Date', index=True, copy=False, compute='_compute_date_planned', store=True, readonly=False,
        help="Delivery date promised by vendor. This date is used to determine expected arrival of products.")
    x_shipping_cost = fields.Float('Shipping Cost', default=0.0, store=True)
    x_shipping_term = fields.Char('Shipping Term')
    x_price_ppn = fields.Float('PPN', default=0.0, compute='_amount_all', store=True)
    x_price_pph = fields.Float('PPH', default=0.0, compute='_amount_all', store=True)
    x_price_tax_shipping = fields.Float('Shipping Tax', default=0.0, compute='_amount_all', store=True)
    x_date_order_parse = fields.Char('Order Date parse', compute="_compute_parse_date")
    x_request_payment_count = fields.Integer(compute="_compute_request_payment", string='Request Payment Count', copy=False, default=0)
    received_ppn = fields.Float(string='PPN', compute='_compute_received_tax_amount')
    received_pph = fields.Float(string='PPh', compute='_compute_received_tax_amount')
    received_price_tax_shipping = fields.Float('Shipping Tax', default=0.0, compute='_compute_received_tax_amount')
    received_total = fields.Float('Received Total', default=0.0, compute='_compute_received_tax_amount')
    is_payment_request_done = fields.Boolean(string='Is Payment Request Done?', default=False)
    is_received = fields.Boolean(
        string='Is received?',
        required=False)

    def _compute_request_payment(self):
        for record in self:
            record.x_request_payment_count = record.env['payment.request'].search_count(
                [('purchase_order_number', '=', record.name), ('state', '=', '2')])

    @api.depends('order_line.price_total', 'x_shipping_cost')
    def _amount_all(self):
        for order in self:
            x_price_ppn = 0.0
            x_price_pph = 0.0
            x_price_tax_shipping = 0.0
            taxes = dict()
            amount_untaxed = amount_tax = 0.0

            for line in order.order_line:
                line._compute_amount()
                amount_untaxed += line.price_subtotal
                amount_tax += line.price_tax

                for tax in line.taxes_id:
                    disc_percentage = line.price_unit * line.x_disc_percentage / 100
                    price_unit = line.price_unit - (disc_percentage + line.x_disc_amount)
                    amount = price_unit * tax.amount / 100 * line.product_qty

                    if taxes.get(tax.description):
                        taxes.update({tax.description: amount + taxes.get(tax.description)})
                    else:
                        taxes.update({tax.description: amount})

            for tax in taxes:
                if tax == 'PT1':
                    x_price_ppn = taxes.get(tax)
                elif tax == 'PT3':
                    x_price_pph = taxes.get(tax)
                else:
                    x_price_tax_shipping = taxes.get(tax)

            currency = order.currency_id or order.partner_id.property_purchase_currency_id or self.env.company.currency_id
            order.update({
                'amount_untaxed': currency.round(amount_untaxed),
                'amount_tax': currency.round(amount_tax),
                'amount_total': amount_untaxed + amount_tax + order.x_shipping_cost,
                'x_price_ppn': x_price_ppn,
                'x_price_pph': x_price_pph,
                'x_price_tax_shipping': x_price_tax_shipping,
            })

    @api.depends('order_line.price_total', 'x_shipping_cost')
    def _compute_received_tax_amount(self):
        for order in self:
            received_ppn = 0.0
            received_pph = 0.0
            received_price_tax_shipping = 0.0
            taxes = dict()
            amount_untaxed = amount_tax = 0.0

            for line in order.order_line:
                if line.qty_received != 0.0:
                    line._compute_amount()
                    amount_untaxed += line.price_subtotal
                    amount_tax += line.price_tax

                    for tax in line.taxes_id:
                        disc_percentage = line.price_unit * line.x_disc_percentage / 100
                        price_unit = line.price_unit - (disc_percentage + line.x_disc_amount)
                        amount = price_unit * tax.amount / 100 * line.product_qty

                        if taxes.get(tax.description):
                            taxes.update({tax.description: amount + taxes.get(tax.description)})
                        else:
                            taxes.update({tax.description: amount})

            for tax in taxes:
                if tax == 'PT1':
                    received_ppn = taxes.get(tax)
                elif tax == 'PT3':
                    received_pph = taxes.get(tax)
                else:
                    received_price_tax_shipping = taxes.get(tax)

            currency = order.currency_id or order.partner_id.property_purchase_currency_id or self.env.company.currency_id
            order.update({
                'received_ppn': received_ppn or 0.0,
                'received_pph': received_pph or 0.0,
                'received_price_tax_shipping': received_price_tax_shipping or 0.0,
                'received_total': amount_untaxed + received_ppn + received_pph + order.x_shipping_cost
            })

    def button_confirm(self):
        for order in self:
            if order.state not in ['draft', 'sent']:
                continue

            map_product = dict()
            map_product_fpb = dict()
            purchase = self.search([('x_fpb_id', '=', order.x_fpb_id.id), ('state', '=', 'purchase')])

            for fpb_detail in order.x_fpb_id.order_details:
                map_product_fpb.update({str(fpb_detail.product_id.id)+fpb_detail.name: fpb_detail.product_qty - fpb_detail.contra_fpb_qty})

            for record in purchase:
                for detail in record.order_line:
                    qty = detail.qty_received if detail.qty_received != 0 else detail.product_qty

                    if map_product.get(str(detail.product_id.id)+detail.name):
                        map_product.update({str(detail.product_id.id)+detail.name: qty + map_product.get(str(detail.product_id.id)+detail.name)})
                    else:
                        map_product.update({str(detail.product_id.id)+detail.name: qty})

            not_valid_product = 0

            for detail in order.order_line:
                if map_product.get(str(detail.product_id.id)+detail.name) and map_product_fpb.get(str(detail.product_id.id)+detail.name):
                    if (detail.product_qty + map_product.get(str(detail.product_id.id)+detail.name)) > map_product_fpb.get(str(detail.product_id.id)+detail.name):
                        not_valid_product = not_valid_product + 1

            if not_valid_product > 0:
                raise ValidationError(_("There have been other purchase order with this FPB Number and product\nOr your RFQ Qty greater than FPB Qty"))

            order._add_supplier_to_product()

            if order._approval_allowed():
                order.button_approve()
            else:
                order.write({'state': 'to approve'})
            if order.partner_id not in order.message_partner_ids:
                order.message_subscribe([order.partner_id.id])

            fpb = order.env['purchase.order.fpb'].search([('id', '=', order.x_fpb_id.id)])
            detail_done = 0
            partial = 0
            in_po = 0

            for detail in order.order_line:
                for x in fpb.order_details:
                    if detail.product_id.id == x.product_id.id and detail.name == x.name:
                        if detail.qty_received == x.product_qty:
                            x.sudo().write({'progress': 'done'})
                        elif x.product_qty - x.product_qty_receive == detail.product_qty:
                            x.sudo().write({'progress': 'po'})
                        else:
                            x.sudo().write({'progress': 'partial'})

            fpb = order.env['purchase.order.fpb'].search([('id', '=', order.x_fpb_id.id)])

            for detail in fpb.order_details:
                if detail.progress == 'done':
                    detail_done += 1

                if detail.progress == 'po':
                    in_po += 1

                if detail.progress == 'partial':
                    partial += 1

            if len(fpb.order_details) == detail_done:
                fpb.sudo().write({'state': '6'})
            elif len(fpb.order_details) == in_po:
                fpb.sudo().write({'state': '5'})
            elif detail_done > 0 or partial > 0 or in_po > 0:
                fpb.sudo().write({'state': '4'})

        return True

    def _compute_parse_date(self):
        for data in self:
            data.x_date_order_parse = datetime.strftime(data.date_order, "%d/%m/%Y")

    @api.onchange('date_planned')
    def _check_date_planned(self):
        for record in self:
            date_now = datetime.strptime(datetime.strftime(datetime.utcnow(), '%Y-%m-%d'), '%Y-%m-%d')
            date_order = datetime.strptime(str(record.date_order).split(' ')[0], '%Y-%m-%d')
            if record.date_planned:
                date_planned = datetime.strptime(str(record.date_planned).split(' ')[0], '%Y-%m-%d')

                if date_planned < date_order:
                    raise Warning('Receipt Date must be greater than Order Deadline')

    @api.onchange('date_order')
    def _check_date_deadline(self):
        for record in self:
            date_now = datetime.strptime(datetime.strftime(datetime.utcnow(), '%Y-%m-%d'), '%Y-%m-%d')
            date_order = datetime.strptime(str(record.date_order).split(' ')[0], '%Y-%m-%d')

            if date_order < date_now:
                raise Warning('Order Deadline must be greater than today')

    def button_cancel(self):
        for order in self:
            for inv in order.invoice_ids:
                if inv and inv.state not in ('cancel', 'draft'):
                    raise UserError(
                        _("Unable to cancel this purchase order. You must first cancel the related vendor bills."))

        self.write({'state': 'cancel'})

        if self.state == 'cancel':
            fpb = self.env['purchase.order.fpb'].search([('id', '=', self.x_fpb_id.id)])
            fpb.write({'state': '3'})

            for detail in fpb.order_details:
                for line in self.order_line:
                    if detail.product_id.id == line.product_id.id and detail.name == line.name:
                        detail.write({'progress': 'waiting'})

    def button_receive_service(self):
        for x in self.order_line:
            if x.product_id.type == 'service' and x.qty_to_invoice == 0:
                x.qty_to_invoice = x.product_qty

    def button_contra_fpb(self):
        vals = []
        for x in self.order_line:
            if x.qty_received != x.product_qty:
                fpb_line_id = self.x_fpb_id.order_details.filtered(lambda y: x.product_id.id == y.product_id.id and x.name == y.name)
                vals.append((0, 0, {
                    'contra_line_id': fpb_line_id.id,
                    'contra_product_id': x.product_id.id,
                    'contra_product_barcode': x.product_id.barcode,
                    'contra_product_qty': x.product_qty - x.qty_received,
                    'description': x.name,
                }))

        obj = self.env['purchase.order.contra.fpb'].create({
            'fpb_id': self.x_fpb_id.id,
            'po_id': self.id,
            'contra_details': vals
        })

        result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.purchase_contra_fpb')

        if len(obj) > 1:
            result['domain'] = [('id', '=', obj.id)]
        elif len(obj) == 1:
            res = self.env.ref('purchase_extends.purchase_order_contra_fpb_form', False)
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

    def action_create_invoice(self):
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        invoice_vals_list = []

        for order in self:
            if order.invoice_status != 'to invoice':
                continue

            order = order.with_company(order.company_id)
            pending_section = None
            invoice_vals = order._prepare_invoice()

            for line in order.order_line:
                if line.display_type == 'line_section':
                    pending_section = line
                    continue
                if not float_is_zero(line.qty_to_invoice, precision_digits=precision):
                    if pending_section:
                        invoice_vals['invoice_line_ids'].append((0, 0, pending_section._prepare_account_move_line()))
                        pending_section = None
                    invoice_vals['invoice_line_ids'].append((0, 0, line._prepare_account_move_line()))

            if order.x_shipping_cost and order.x_shipping_cost > 0:
                product = self.env['product.template'].search([('name', '=', 'Shipping Cost')])
                if product:
                    res = {
                        'name': "Shipping Cost",
                        'quantity': 1,
                        'price_unit': order.x_shipping_cost,
                        'product_id': product.id,
                    }
                    invoice_vals['invoice_line_ids'].append((0, 0, res))

            invoice_vals_list.append(invoice_vals)

        if not invoice_vals_list:
            raise UserError(_('There is no invoiceable line. If a product has a control policy based on received quantity, please make sure that a quantity has been received.'))

        new_invoice_vals_list = []
        for grouping_keys, invoices in groupby(invoice_vals_list, key=lambda x: (x.get('company_id'), x.get('partner_id'), x.get('currency_id'))):
            origins = set()
            payment_refs = set()
            refs = set()
            ref_invoice_vals = None
            for invoice_vals in invoices:
                if not ref_invoice_vals:
                    ref_invoice_vals = invoice_vals
                else:
                    ref_invoice_vals['invoice_line_ids'] += invoice_vals['invoice_line_ids']
                origins.add(invoice_vals['invoice_origin'])
                payment_refs.add(invoice_vals['payment_reference'])
                refs.add(invoice_vals['ref'])
            ref_invoice_vals.update({
                'ref': ', '.join(refs)[:2000],
                'invoice_origin': ', '.join(origins),
                'payment_reference': len(payment_refs) == 1 and payment_refs.pop() or False,
            })
            new_invoice_vals_list.append(ref_invoice_vals)
        invoice_vals_list = new_invoice_vals_list
        moves = self.env['account.move']
        AccountMove = self.env['account.move'].with_context(default_move_type='in_invoice')

        for vals in invoice_vals_list:
            moves |= AccountMove.with_company(vals['company_id']).create(vals)

        moves.filtered(lambda m: m.currency_id.round(m.amount_total) < 0).action_switch_invoice_into_refund_credit_note()

        return self.action_view_invoice(moves)


class PurchaseOrderLineExtends(models.Model):
    _inherit = ['purchase.order.line']

    x_to = fields.Char('To')
    x_date_planned_parse = fields.Char("Parse Delivery Date", compute='_compute_parse_date')
    x_disc_percentage = fields.Float('Disc(%)', default=0.0)
    x_disc_amount = fields.Float('Disc(Rp)', default=0.0)
    x_guarantee = fields.Selection([
        ('shop', 'Shop'),
        ('service', 'Customer Service')
    ], string="Guarantee", copy=False, default='shop', tracking=True)
    x_duration = fields.Integer(string="Duration")
    x_note = fields.Char('Note')
    x_fpb_id = fields.Many2one(related='order_id.x_fpb_id')

    def _compute_parse_date(self):
        for data in self:
            data.x_date_planned_parse = datetime.strftime(data.date_planned, "%d/%m/%Y")

    @api.depends('product_qty', 'price_unit', 'taxes_id', 'x_disc_percentage', 'x_disc_amount')
    def _compute_amount(self):
        for line in self:
            vals = line._prepare_compute_all_values()
            taxes = line.taxes_id.compute_all(
                vals['price_unit'],
                vals['currency_id'],
                vals['product_qty'],
                vals['product'],
                vals['partner'])
            line.update({
                'price_tax': sum(t.get('amount', 0.0) for t in taxes.get('taxes', [])),
                'price_total': taxes['total_included'],
                'price_subtotal': taxes['total_excluded'],
            })

    def _prepare_compute_all_values(self):
        self.ensure_one()
        disc_percentage = self.price_unit * self.x_disc_percentage / 100
        price_unit = self.price_unit - (disc_percentage + self.x_disc_amount)
        return {
            'price_unit': price_unit,
            'currency_id': self.order_id.currency_id,
            'product_qty': self.product_qty,
            'product': self.product_id,
            'partner': self.order_id.partner_id,
        }

    def _prepare_account_move_line(self, move=False):
        vals = super(PurchaseOrderLineExtends, self)._prepare_account_move_line(move)
        vals["discount"] = self.x_disc_percentage
        vals["discount_amount"] = self.x_disc_amount
        return vals
