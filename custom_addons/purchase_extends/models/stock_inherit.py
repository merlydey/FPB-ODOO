from odoo import fields, models, api, _
from odoo.exceptions import AccessError, UserError, ValidationError


class StockMoveLineInherit(models.Model):
    _inherit = 'stock.move.line'

    @api.onchange('qty_done')
    def _check_qty(self):
        for record in self:
            demand = record.move_id.product_qty
            qty_contra = 0

            if record.move_id.picking_id.purchase_id:
                purchase_id = record.move_id.picking_id.purchase_id
                contra_fpb = self.env['purchase.order.contra.fpb'].search([('fpb_id', '=', purchase_id.x_fpb_id.id), ('po_id', '=', purchase_id.id), ('state', '=', '2')])

                details_contra = dict()
                if contra_fpb:
                    for contra in contra_fpb:
                        for detail in contra_fpb.contra_details:
                            details_contra.update({detail.contra_product_id.id: detail.contra_product_qty})

                if details_contra:
                    qty_contra = details_contra.get(record.product_id.id)

            demand = demand - qty_contra

            if record.qty_done > demand:
                raise ValidationError(_("Qty done not valid\nPlease check your Demand qty or your Contra FPB qty"))

    def _get_aggregated_product_quantities(self, **kwargs):
        aggregated_move_lines = {}

        index = 0

        for move_line in self:
            name = move_line.product_id.display_name
            description = move_line.move_id.description_picking
            if description == name or description == move_line.product_id.name:
                description = False
            uom = move_line.product_uom_id
            line_key = str(index) + "_" + str(move_line.product_id.id) + "_" + name + (description or "") + "uom " + str(uom.id)


            po_line = move_line.move_id.purchase_line_id
            price = po_line.price_unit
            disc_percentage = price * po_line.x_disc_percentage / 100
            disc_amount = po_line.x_disc_amount
            disc = disc_percentage + disc_amount

            sub_total = (price - disc) * move_line.qty_done

            if line_key not in aggregated_move_lines:
                aggregated_move_lines[line_key] = {'name': name,
                                                   'description': description,
                                                   'qty_done': move_line.qty_done,
                                                   'product_uom': uom.name,
                                                   'product_uom_rec': uom,
                                                   'price': price,
                                                   'disc': disc,
                                                   'sub_total': sub_total,
                                                   'product': move_line.product_id}
            else:
                aggregated_move_lines[line_key]['qty_done'] += move_line.qty_done
            index += 1
        return aggregated_move_lines

    def _get_aggregated_product_price(self, **kwargs):
        aggregated_move_lines = {}
        source = self[0].origin
        purchase_order = None

        if source:
            purchase_order = self.env['purchase.order'].search([('name', '=', source)])

        index = 0

        tot_sub_total = .0
        tot_ppn = .0
        tot_pph = .0
        tot_ppn_1 = .0
        total = .0

        taxes = dict()

        for move_line in self:
            po_line = move_line.move_id.purchase_line_id

            price = po_line.price_unit
            disc_percentage = price * po_line.x_disc_percentage / 100
            disc_amount = po_line.x_disc_amount
            disc = disc_percentage + disc_amount

            for tax in po_line.taxes_id:
                price_unit = price - disc
                amount = purchase_order.company_id.currency_id.round(price_unit * tax.amount / 100 * move_line.qty_done)

                if taxes.get(tax.description):
                    taxes.update({tax.description: amount + taxes.get(tax.description)})
                else:
                    taxes.update({tax.description: amount})

            sub_total = (price - disc) * move_line.qty_done
            tot_sub_total += sub_total
            shipping_cost = purchase_order.x_shipping_cost
            index += 1

        for tax in taxes:
            if tax == 'PT1':
                tot_ppn = taxes.get(tax)
            elif tax == 'PT3':
                tot_pph = taxes.get(tax)
            else:
                tot_ppn_1 = taxes.get(tax)

        total = tot_sub_total + tot_ppn + tot_ppn_1 + tot_pph + shipping_cost
        data = {
            'sub_total': tot_sub_total,
            'ppn': tot_ppn,
            'pph': tot_pph,
            'ppn_1': tot_ppn_1,
            'total': total,
            'shipping_cost': shipping_cost
        }

        return data


class StockPickingInherit(models.Model):
    _inherit = 'stock.picking'

    x_fpb_number = fields.Char('FPB Number')
    receiver = fields.Char('Receiver')

    def action_cancel(self):
        res = super().action_cancel()

        for y in self.purchase_id.x_fpb_id.order_details:
            for move_line in self.move_ids_without_package:
                if move_line.product_id == y.product_id:
                    if y.progress == 'po':
                        y.sudo().progress = 'partial'
                    elif y.progress == 'partial':
                        y.sudo().progress = 'po'

        self.purchase_id.x_fpb_id.compute_last_state()

        return res

    @api.model
    def create(self, values):
        # Add code here
        res = super(StockPickingInherit, self).create(values)

        for record in res:
            purchase_order = record.env['purchase.order'].sudo().search([('name', '=', record.origin)])

            if purchase_order:
                record.x_fpb_number = purchase_order.x_fpb_id.no_fpb

        for y in res.purchase_id.x_fpb_id.order_details:
            for move_line in res.move_ids_without_package:
                if move_line.product_id == y.product_id:
                    if y.progress == 'po':
                        y.sudo().progress = 'partial'
                    elif y.progress == 'partial':
                        y.sudo().progress = 'po'

        res.purchase_id.x_fpb_id.compute_last_state()

        return res

    def button_validate(self):
        res = super(StockPickingInherit, self).button_validate()
        if res is True:
            for picking in self:
                purchase_order = picking.purchase_id

                if purchase_order:
                    for detail in purchase_order.order_line:
                        for fpb_detail in purchase_order.x_fpb_id.order_details:
                            if fpb_detail.product_id == detail.product_id and fpb_detail.name == detail.name:
                                # if detail.qty_received == fpb_detail.product_qty + fpb_detail.contra_fpb_qty:
                                if fpb_detail.product_qty_receive == fpb_detail.product_qty + fpb_detail.contra_fpb_qty:
                                    if fpb_detail.contra_fpb_qty != 0:
                                        fpb_detail.sudo().progress = 'close'
                                    else:
                                        fpb_detail.sudo().progress = 'done'
                                else:
                                    fpb_detail.sudo().progress = 'partial'

                picking.purchase_id.x_fpb_id.compute_last_state()

        return res
