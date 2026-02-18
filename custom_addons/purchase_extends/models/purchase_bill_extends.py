from datetime import datetime, time
from dateutil.relativedelta import relativedelta
from itertools import groupby
from pytz import timezone, UTC
from werkzeug.urls import url_encode

from odoo import api, fields, models, _
from odoo.osv import expression
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT
from odoo.tools.float_utils import float_is_zero
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import formatLang, get_lang
from odoo.http import content_disposition, request


class PurchaseBillExtends(models.Model):
    _inherit = 'account.move'

    is_payment_request_done = fields.Boolean(string='Is Payment Request Done?', default=False)
    x_request_payment_count = fields.Integer(compute="_compute_request_payment", string='Request Payment Count', copy=False, default=0)

    def _compute_request_payment(self):
        for record in self:
            record.x_request_payment_count = record.env['payment.request.line'].search_count(
                [('vendor_bill_id', '=', record.id), ('state', 'not in', ('1', '0'))])

    def action_payment_request(self):
        vals = []
        partner_id = None
        received_total = 0
        picking_number = []
        picking_date = []
        purchase_date = []
        po_number = []
        detail = []

        for record in self:
            if not partner_id:
                partner_id = record.partner_id

            if record.partner_id.id != partner_id.id:
                raise ValidationError(_("You can't create payments with different vendor."))

            if record.payment_state in ('paid', 'reversed'):
                raise ValidationError(_("The only payment state allowed is unpaid and partially paid!"))

            if record.invoice_origin:
                po_number = record.invoice_origin.split(", ")

            received_total += record.amount_residual
            purchase_order = record.env['purchase.order'].search([('name', '=', record.invoice_origin)])
            date_po = purchase_order.date_order.strftime("%d/%m/%Y")
            total = '{:,.2f}'.format(purchase_order.amount_total)
            picks = []
            shipping_cost = '{:,.2f}'.format(purchase_order.x_shipping_cost)
            picking_ids = record.env['stock.picking'].search([('origin', '=', po_number), ('state', '=', 'done')])

            purchase_date.append(date_po)

            for pick in picking_ids:
                picks.append(pick.name + "  " + pick.date.strftime("%d/%m/%Y") + "  " + str('{:,.2f}'.format(pick.move_line_ids._get_aggregated_product_price()['total'])))
                picking_number.append(pick.name)
                picking_date.append(pick.date.strftime("%d/%m/%Y"))

            detail.append(purchase_order.name + "  " + date_po + "  " + str(total) + "  Ongkir: " + str(shipping_cost) + "\n  " + "\n  ".join(picks))

            vals.append((0, 0, {
                'vendor_bill_id': record.id,
                'amount_bill': record.amount_residual,
                'remaining_payment': record.amount_residual
            }))

        obj = self.env['payment.request'].create({
                'payment_request_type': 'vendor_bill',
                'state': "1",
                'purchase_order_number': ", ".join(po_number),
                'amount_source_document': received_total,
                'partner_id': partner_id.id,
                'purchase_order_date': ", ".join(purchase_date),
                'vendor_name': partner_id.name,
                'picking_ids': picking_ids.ids,
                'vendor_address': partner_id.street if partner_id.street else "-" + partner_id.street2 if partner_id.street2 else "" + partner_id.city if partner_id.city else "",
                'picking_number': ", ".join(picking_number),
                'picking_date_information': ", ".join(picking_date),
                'payment_request_line': vals,
                'detail': "\n".join(detail)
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

        payment_request = self.env['payment.request.line'].search([('vendor_bill_id', '=', self.id), ('state', 'not in', ('1', '0'))]).payment_request_id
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


    def _recompute_tax_lines(self, recompute_tax_base_amount=False, tax_rep_lines_to_recompute=None):
        """ Compute the dynamic tax lines of the journal entry.

        :param recompute_tax_base_amount: Flag forcing only the recomputation of the `tax_base_amount` field.
        """
        self.ensure_one()
        in_draft_mode = self != self._origin

        def _serialize_tax_grouping_key(grouping_dict):
            ''' Serialize the dictionary values to be used in the taxes_map.
            :param grouping_dict: The values returned by '_get_tax_grouping_key_from_tax_line' or '_get_tax_grouping_key_from_base_line'.
            :return: A string representing the values.
            '''
            return '-'.join(str(v) for v in grouping_dict.values())

        def _compute_base_line_taxes(base_line):
            ''' Compute taxes amounts both in company currency / foreign currency as the ratio between
            amount_currency & balance could not be the same as the expected currency rate.
            The 'amount_currency' value will be set on compute_all(...)['taxes'] in multi-currency.
            :param base_line:   The account.move.line owning the taxes.
            :return:            The result of the compute_all method.
            '''
            move = base_line.move_id

            if move.is_invoice(include_receipts=True):
                handle_price_include = True
                sign = -1 if move.is_inbound() else 1
                quantity = base_line.quantity
                is_refund = move.move_type in ('out_refund', 'in_refund')
                price_unit = base_line.price_unit - (
                            (base_line.price_unit * base_line.discount / 100.0) + base_line.discount_amount)
                price_unit_wo_discount = sign * price_unit
            else:
                handle_price_include = False
                quantity = 1.0
                tax_type = base_line.tax_ids[0].type_tax_use if base_line.tax_ids else None
                is_refund = (tax_type == 'sale' and base_line.debit) or (tax_type == 'purchase' and base_line.credit)
                price_unit_wo_discount = base_line.amount_currency

            balance_taxes_res = base_line.tax_ids._origin.with_context(
                force_sign=move._get_tax_force_sign()).compute_all(
                price_unit_wo_discount,
                currency=base_line.currency_id,
                quantity=quantity,
                product=base_line.product_id,
                partner=base_line.partner_id,
                is_refund=is_refund,
                handle_price_include=handle_price_include,
            )

            if move.move_type == 'entry':
                repartition_field = is_refund and 'refund_repartition_line_ids' or 'invoice_repartition_line_ids'
                repartition_tags = base_line.tax_ids.flatten_taxes_hierarchy().mapped(repartition_field).filtered(
                    lambda x: x.repartition_type == 'base').tag_ids
                tags_need_inversion = self._tax_tags_need_inversion(move, is_refund, tax_type)
                if tags_need_inversion:
                    balance_taxes_res['base_tags'] = base_line._revert_signed_tags(repartition_tags).ids
                    for tax_res in balance_taxes_res['taxes']:
                        tax_res['tag_ids'] = base_line._revert_signed_tags(
                            self.env['account.account.tag'].browse(tax_res['tag_ids'])).ids

            return balance_taxes_res

        taxes_map = {}

        # ==== Add tax lines ====
        to_remove = self.env['account.move.line']
        for line in self.line_ids.filtered('tax_repartition_line_id'):
            grouping_dict = self._get_tax_grouping_key_from_tax_line(line)
            grouping_key = _serialize_tax_grouping_key(grouping_dict)
            if grouping_key in taxes_map:
                # A line with the same key does already exist, we only need one
                # to modify it; we have to drop this one.
                to_remove += line
            else:
                taxes_map[grouping_key] = {
                    'tax_line': line,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                }
        if not recompute_tax_base_amount:
            self.line_ids -= to_remove

        # ==== Mount base lines ====
        for line in self.line_ids.filtered(lambda line: not line.tax_repartition_line_id):
            # Don't call compute_all if there is no tax.
            if not line.tax_ids:
                if not recompute_tax_base_amount:
                    line.tax_tag_ids = [(5, 0, 0)]
                continue

            compute_all_vals = _compute_base_line_taxes(line)

            # Assign tags on base line
            if not recompute_tax_base_amount:
                line.tax_tag_ids = compute_all_vals['base_tags'] or [(5, 0, 0)]

            tax_exigible = True
            for tax_vals in compute_all_vals['taxes']:
                grouping_dict = self._get_tax_grouping_key_from_base_line(line, tax_vals)
                grouping_key = _serialize_tax_grouping_key(grouping_dict)

                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_vals['tax_repartition_line_id'])
                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id

                if tax.tax_exigibility == 'on_payment':
                    tax_exigible = False

                taxes_map_entry = taxes_map.setdefault(grouping_key, {
                    'tax_line': None,
                    'amount': 0.0,
                    'tax_base_amount': 0.0,
                    'grouping_dict': False,
                })
                taxes_map_entry['amount'] += tax_vals['amount']
                taxes_map_entry['tax_base_amount'] += self._get_base_amount_to_display(tax_vals['base'], tax_repartition_line, tax_vals['group'])
                taxes_map_entry['grouping_dict'] = grouping_dict
            if not recompute_tax_base_amount:
                line.tax_exigible = tax_exigible

        # ==== Pre-process taxes_map ====
        taxes_map = self._preprocess_taxes_map(taxes_map)

        # ==== Process taxes_map ====
        for taxes_map_entry in taxes_map.values():
            # The tax line is no longer used in any base lines, drop it.
            if taxes_map_entry['tax_line'] and not taxes_map_entry['grouping_dict']:
                if not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            currency = self.env['res.currency'].browse(taxes_map_entry['grouping_dict']['currency_id'])

            # Don't create tax lines with zero balance.
            if currency.is_zero(taxes_map_entry['amount']):
                if taxes_map_entry['tax_line'] and not recompute_tax_base_amount:
                    self.line_ids -= taxes_map_entry['tax_line']
                continue

            # tax_base_amount field is expressed using the company currency.
            tax_base_amount = currency._convert(taxes_map_entry['tax_base_amount'], self.company_currency_id, self.company_id, self.date or fields.Date.context_today(self))

            # Recompute only the tax_base_amount.
            if recompute_tax_base_amount:
                if taxes_map_entry['tax_line']:
                    taxes_map_entry['tax_line'].tax_base_amount = tax_base_amount
                continue

            balance = currency._convert(
                taxes_map_entry['amount'],
                self.company_currency_id,
                self.company_id,
                self.date or fields.Date.context_today(self),
            )
            to_write_on_line = {
                'amount_currency': taxes_map_entry['amount'],
                'currency_id': taxes_map_entry['grouping_dict']['currency_id'],
                'debit': balance > 0.0 and balance or 0.0,
                'credit': balance < 0.0 and -balance or 0.0,
                'tax_base_amount': tax_base_amount,
            }

            if taxes_map_entry['tax_line']:
                # Update an existing tax line.
                if tax_rep_lines_to_recompute and taxes_map_entry['tax_line'].tax_repartition_line_id not in tax_rep_lines_to_recompute:
                    continue

                taxes_map_entry['tax_line'].update(to_write_on_line)
            else:
                # Create a new tax line.
                create_method = in_draft_mode and self.env['account.move.line'].new or self.env['account.move.line'].create
                tax_repartition_line_id = taxes_map_entry['grouping_dict']['tax_repartition_line_id']
                tax_repartition_line = self.env['account.tax.repartition.line'].browse(tax_repartition_line_id)

                if tax_rep_lines_to_recompute and tax_repartition_line not in tax_rep_lines_to_recompute:
                    continue

                tax = tax_repartition_line.invoice_tax_id or tax_repartition_line.refund_tax_id
                taxes_map_entry['tax_line'] = create_method({
                    **to_write_on_line,
                    'name': tax.name,
                    'move_id': self.id,
                    'company_id': self.company_id.id,
                    'company_currency_id': self.company_currency_id.id,
                    'tax_base_amount': tax_base_amount,
                    'exclude_from_invoice_tab': True,
                    'tax_exigible': tax.tax_exigibility == 'on_invoice',
                    **taxes_map_entry['grouping_dict'],
                })

            if in_draft_mode:
                taxes_map_entry['tax_line'].update(taxes_map_entry['tax_line']._get_fields_onchange_balance(force_computation=True))


class PaymentRequest(models.Model):
    _inherit = 'payment.request'

    def button_confirm(self):
        for record in self:
            if record.remaining_payment == 0:
                for line in record.payment_request_line:
                    vendor_bill = self.env['account.move'].search([('id', '=', line.vendor_bill_id.id)])
                    vendor_bill.is_payment_request_done = True

        return super(PaymentRequest,self).button_confirm()


class AccountMoveLineInherit(models.Model):
    _inherit = 'account.move.line'

    discount_amount = fields.Float(string='Discount (Rp)')

    @api.onchange('quantity', 'discount', 'price_unit', 'tax_ids', 'discount_amount')
    def _onchange_price_subtotal(self):
        for line in self:
            if not line.move_id.is_invoice(include_receipts=True):
                continue

            line.update(line._get_price_total_and_subtotal())
            line.update(line._get_fields_onchange_subtotal())

    def _get_price_total_and_subtotal(self, price_unit=None, quantity=None, discount=None, currency=None, product=None, partner=None, taxes=None, move_type=None):
        self.ensure_one()
        return self._get_price_total_and_subtotal_model(
            price_unit=self.price_unit if price_unit is None else price_unit,
            quantity=self.quantity if quantity is None else quantity,
            discount=self.discount if discount is None else discount,
            currency=self.currency_id if currency is None else currency,
            product=self.product_id if product is None else product,
            partner=self.partner_id if partner is None else partner,
            taxes=self.tax_ids if taxes is None else taxes,
            move_type=self.move_id.move_type if move_type is None else move_type,
            discount_amount=self.discount_amount
        )

    @api.model
    def _get_price_total_and_subtotal_model(self, price_unit, quantity, discount, currency, product, partner, taxes, move_type, discount_amount=None):
        ''' This method is used to compute 'price_total' & 'price_subtotal'.

        :param price_unit:  The current price unit.
        :param quantity:    The current quantity.
        :param discount:    The current discount.
        :param currency:    The line's currency.
        :param product:     The line's product.
        :param partner:     The line's partner.
        :param taxes:       The applied taxes.
        :param move_type:   The type of the move.
        :return:            A dictionary containing 'price_subtotal' & 'price_total'.
        '''
        res = {}

        # Compute 'price_subtotal'.
        line_discount_price_unit = price_unit * (1 - (discount / 100.0))

        if discount_amount:
            line_discount_price_unit = price_unit - ((price_unit * discount / 100.0) + discount_amount)

        subtotal = quantity * line_discount_price_unit

        # Compute 'price_total'.
        if taxes:
            taxes_res = taxes._origin.with_context(force_sign=1).compute_all(line_discount_price_unit,
                                                                             quantity=quantity, currency=currency, product=product, partner=partner, is_refund=move_type in ('out_refund', 'in_refund'))
            res['price_subtotal'] = taxes_res['total_excluded']
            res['price_total'] = taxes_res['total_included']
        else:
            res['price_total'] = res['price_subtotal'] = subtotal
        #In case of multi currency, round before it's use for computing debit credit
        if currency:
            res = {k: currency.round(v) for k, v in res.items()}
        return res

    @api.model_create_multi
    def create(self, vals_list):
        lines = super(AccountMoveLineInherit, self).create(vals_list)

        for line in lines:
            line.price_unit = line.price_unit + line.discount_amount

        return lines
