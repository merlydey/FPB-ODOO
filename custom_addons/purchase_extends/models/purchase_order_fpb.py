from datetime import datetime, time
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class PurchaseOrderFpb(models.Model):
    _name = "purchase.order.fpb"
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin']
    _description = "Form Permintaan Barang"
    _order = 'state asc'

    def _get_picking_in(self):
        pick_in = self.env.ref('stock.picking_type_in', raise_if_not_found=False)
        company = self.env.company
        if not pick_in or pick_in.sudo().warehouse_id.company_id.id != company.id:
            pick_in = self.env['stock.picking.type'].search(
                [('warehouse_id.company_id', '=', company.id), ('code', '=', 'incoming')],
                limit=1,
            )
        return pick_in

    def _get_partner(self):
        res_partner = self.env.ref('res.partner', raise_if_not_found=False)
        company = self.env.company
        if not res_partner or res_partner.sudo().company_id.id != company.id:
            res_partner = self.env['res.partner'].search(
                [('company_id.id', '=', company.id)],
                limit=1,
            )
        return res_partner

    department = fields.Char('Division')
    no_fpb = fields.Char('FPB Number', index=True, required=True, copy=False, default='New')
    date_fpb = fields.Date('FPB Date', default=fields.Date.context_today)
    receive_date = fields.Date('Receive Date', default=fields.Date.context_today)
    requester = fields.Char('Requester')
    billing_address = fields.Many2one('res.partner', 'Billing Address',
                                      domain="[('category_id', '=', False), ('supplier_rank', '=', 0), ('customer_rank', '=', 0), ('type', '=', 'invoice')]")
    attachment = fields.Binary('Attachment')
    company_id = fields.Many2one('res.company', 'Company', index=True,
                                 default=lambda self: self.env.company.id)
    division_id = fields.Many2one(
        'res.division',
        string='Category Division',
        default=lambda self: self.env.user.default_division_id.id,
        tracking=True
    )
    company_name = fields.Char(related='company_id.name', store=True, readonly=False)
    picking_type_id = fields.Many2one('stock.picking.type', 'Deliver To',
                                      domain="['|', ('warehouse_id', '=', False), ('warehouse_id.company_id', '=', company_id), ('code', '=', 'incoming')]",
                                      default=_get_picking_in,
                                      help="This will determine operation type of incoming shipment")
    note = fields.Text('Note')
    state = fields.Selection([
        ('1', 'Sent'),
        ('2', 'Confirm'),
        ('3', 'Quotation'),
        ('4', 'Partial PO'),
        ('99', 'Rejected'),
        ('5', 'Purchase Order'),
        ('6', 'Done'),
        ('0', 'Cancelled')
    ], string='Status', readonly=True, index=True, copy=False, default='1', tracking=True)
    order_details = fields.One2many('purchase.order.fpb.details', 'order_id', string='Order Details',
                                    states={'reject': [('readonly', True)], 'confirm': [('readonly', True)]}, copy=True)
    product_id = fields.Many2one('product.product', related='order_details.product_id', string='Product',
                                 readonly=False)
    rfq_count = fields.Integer(compute="_compute_count_all", string='RFQ')
    po_count = fields.Integer(compute="_compute_count_all", string='Purchase Order')
    contra_fpb_count = fields.Integer(compute="_compute_count_all", string='Contra FPB')
    category = fields.Many2one('purchase.order.category.fpb', string='Category')
    buyer_ids = fields.Many2many('res.partner', string='Buyer')
    is_can_add_rfq = fields.Boolean(compute='_compute_is_can_add_rfq',
                                    string='Can add RFQ?')
    last_state = fields.Char('Last State', compute="compute_last_state")
    latest_approval = fields.Date(string='Latest Approval')

    @api.depends('order_details')
    def _compute_is_can_add_rfq(self):
        po_obj = self.env['purchase.order'].sudo().search(
            [('x_fpb_id', '=', self.id), ('state', 'in', ['purchase', 'done', 'to approve'])])
        is_queued = False
        for x in self.order_details:
            if x.progress in ['draft', 'waiting', 'partial', 'progress']:
                is_queued = True

        if po_obj and not is_queued:
            self.is_can_add_rfq = False
        else:
            self.is_can_add_rfq = True

    def _compute_count_all(self):
        PurchaseOrder = self.env['purchase.order']
        ContraFPB = self.env['purchase.order.contra.fpb']

        for record in self:
            record.rfq_count = PurchaseOrder.sudo().search_count(
                [('x_fpb_id', '=', record.id), ('state', 'in', ('sent', 'draft', 'purchase'))])
            record.po_count = PurchaseOrder.sudo().search_count([('x_fpb_id', '=', record.id), ('state', '=', 'purchase')])
            record.contra_fpb_count = ContraFPB.sudo().search_count([('fpb_id', '=', record.id)])

    def open_rfq_logs(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'RFQ Logs',
            'view_mode': 'tree',
            'res_model': 'purchase.order',
            'domain': [('x_fpb_id', '=', self.id), ('state', '=', 'sent')],
            'context': {'default_x_fpb_id': self.id}
        }

    @api.depends('no_fpb')
    def name_get(self):
        result = []
        for fpb in self:
            name = fpb.no_fpb
            result.append((fpb.id, name))
        return result

    def compute_last_state(self):
        for fpb in self:
            rfq = fpb.env["purchase.order"].search([('x_fpb_id', '=', fpb.id)])
            contra = fpb.env['purchase.order.contra.fpb'].search([('fpb_id', '=', fpb.id)])

            state = fpb.state
            mapper_product = dict()
            done = 0
            partial = 0
            in_rfq = 0
            in_po = 0

            if rfq:
                for detail in rfq.order_line:
                    mapper_product.update({detail.product_id: True})

            if contra:
                for contra_detail in contra.contra_details:
                    mapper_product.update({contra_detail.contra_line_id.product_id: True})

            for detail_fpb in fpb.order_details:
                if not mapper_product.get(detail_fpb.product_id):
                    detail_fpb.sudo().write({'progress': 'waiting'})

                if detail_fpb.progress == "done":
                    done += 1
                elif detail_fpb.progress == "partial":
                    partial += 1
                elif detail_fpb.progress == "progress":
                    in_rfq += 1
                elif detail_fpb.progress == "po":
                    in_po += 1
                elif detail_fpb.progress == "close":
                    done += 1

            if len(fpb.order_details) == done:
                state = '6'
            elif len(fpb.order_details) == in_po + done:
                state = '5'
            elif done > 0 or partial > 0:
                state = '4'

            fpb.sudo().write({'state': state})
            fpb.sudo().last_state = state

    @api.model
    def create(self, vals):

        if not vals.get('category'):
            if self.env.user.fpb_category_ids:
                vals['category'] = self.env.user.fpb_category_ids[0].id

        if vals.get('no_fpb', 'New') == 'New':

            seq_date = None

            if 'date_fpb' in vals:
                seq_date = fields.Datetime.context_timestamp(
                    self,
                    fields.Datetime.to_datetime(vals['date_fpb'])
                )

            vals['no_fpb'] = self.env['ir.sequence'].next_by_code(
                'purchase.order.fpb',
                sequence_date=seq_date
            ) or '/'

        return super(PurchaseOrderFpb, self).create(vals)

    def write(self, vals):
        not_valid_qty = 0

        if self.order_details:
            for detail in self.order_details:
                if detail.product_qty < 1:
                    not_valid_qty += 1

        # if not_valid_qty > 0:
        #     raise UserError('Qty must be greater then 0')

        return super(PurchaseOrderFpb, self).write(vals)

    def button_confirm(self):
        for fpb in self:
            if not fpb.order_details:
                raise ValidationError(_('Column Product is empty\nPlease fill one or more Product in Column Product!'))

            if fpb.state not in ['1']:
                continue

            if len(fpb.order_details.ids) < 1:
                raise odoo.exceptions.Warning(
                    'Column Product is empty\nPlease fill one or more Product in Column Product')

            for detail in fpb.order_details:
                detail.write({'progress': 'waiting'})

            fpb.write({'state': '2'})
        return True

    def button_reject(self):
        self.write({'state': '99'})

    def button_cancel(self):
        self.write({'state': '0'})

    def button_send_rfq(self):
        details = self.order_details
        order_line = []
        i = 0
        uid = self._uid
        ResUser = self.env['res.users']
        admin = self.env.is_admin()
        user = ResUser.search([('id', '=', uid)])
        partner_id = user.partner_id.id

        for detail in details:
            if not admin and detail.buyer_id.id != partner_id:
                continue

            if (detail.product_qty + detail.contra_fpb_qty) != detail.product_qty_receive:
                if detail.progress != "po" and detail.progress != "done" and detail.progress != "cancel" and detail.progress != "close":
                    data = [
                        i,
                        'fpb_' + str(i + 1),
                        {
                            'product_id': detail.product_id.id,
                            'product_qty': detail.product_qty + detail.contra_fpb_qty - detail.product_qty_receive,
                            'product_uom': detail.product_uom.id,
                            'name': detail.name,
                            'x_to': detail.to
                        }
                    ]
                    order_line.append(data)

                if detail.progress == 'draft' or detail.progress == 'waiting' or detail.progress == 'progress':
                    detail.sudo().write({'progress': 'progress'})

        if not order_line:
            raise ValidationError(_('You are not included as a BUYER in one of the items. RFQ can only created by related BUYER.'))

        rfq = self.env['purchase.order'].create({
            'x_fpb_id': self.id,
            'state': 'sent',
            'picking_type_id': self.picking_type_id.id,
            'order_line': order_line,
        })

        self.sudo().write({'state': '3'})

        return self.action_view_rfq(rfq)

    def action_view_rfq(self, rfq):
        result = self.env['ir.actions.act_window']._for_xml_id('purchase.purchase_rfq')

        if len(rfq) > 1:
            result['domain'] = [('x_fpb_id', '=', rfq.x_fpb_id)]
        elif len(rfq) == 1:
            res = self.env.ref('purchase.purchase_order_form', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = rfq.id
        else:
            result = {'type': 'ir.actions.act_window_close'}

        return result

    def button_contra_fpb(self):
        return self.env['ir.actions.act_window']._for_xml_id('purchase_extends.purchase_contra_fpb')
        # res = self.env.ref('purchase_extends.purchase_order_contra_fpb_form', False)
        # form_view = [(res and res.id or False, 'form')]
        # result['views'] = form_view + [(state, view) for state, view in result['views'] if
        #                                view != 'form']
        #
        # return result


class PurchaseOrderFpbDetails(models.Model):
    _name = 'purchase.order.fpb.details'
    _description = 'Purchase Order FPB Details'
    _order = 'id'

    name = fields.Text(string='Information')
    product_qty = fields.Float(string='Quantity', digits='Product Unit of Measure', required=True)
    product_uom = fields.Many2one('uom.uom', string='Unit of Measure',
                                  domain="[('category_id', '=', product_uom_category_id)]")
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id')
    product_barcode = fields.Char(string='Barcode')
    product_id = fields.Many2one('product.product', string='Product', domain=[('purchase_ok', '=', True)],
                                 change_default=True, required=True)
    product_name = fields.Char('Name of Product')
    product_uom_name = fields.Char('Uom Name')
    order_id = fields.Many2one('purchase.order.fpb', string='Order Details', index=True, required=True
                               , ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Company', index=True,
                                 default=lambda self: self.env.company.id)
    state = fields.Selection(related='order_id.state', store=True, readonly=False)
    date_order = fields.Date(related='order_id.date_fpb', string='Date of FPB', readonly=True)
    product_qty_po = fields.Float(string='Qty PO', compute='_compute_count_rfq_qty', default=0, readonly=True)
    contra_fpb_qty = fields.Float(string='Qty Contra FPB', default=0, readonly=True)
    product_qty_receive = fields.Float(string='Qty Receive', compute='_compute_count_rfq_qty', default=0, readonly=True)
    to = fields.Char("To", required=True)
    is_replaced_product = fields.Boolean(string='Replaced Product?', default=False)
    buyer_ids = fields.Many2many(related='order_id.buyer_ids', readonly=True)
    buyer_id = fields.Many2one('res.partner', string='Buyer')
    progress = fields.Selection([
        ('draft', 'Draft'),
        ('waiting', 'Waiting RFQ'),
        ('partial', 'Partial PO'),
        ('progress', 'In RFQ'),
        ('po', 'Purchase Order'),
        ('done', 'Done'),
        ('cancel', 'Cancel'),
        ('close', 'Close')
    ], string='Progress', readonly=True, copy=False, default='draft', store=True)

    def name_get(self):
        res = []
        for record in self:
            name = record.product_id.name + " (" + record.name + ")"
            res += [(record.id, name)]
        return res

    @api.onchange('product_id')
    def onchange_product_id(self):
        if not self.product_id:
            return

        self._product_id_change()

    def _product_id_change(self):
        if not self.product_id:
            return

        self.product_uom = self.product_id.uom_po_id or self.product_id.uom_id
        self.product_name = self.product_id.name
        self.product_uom_name = self.product_uom.name
        self.product_barcode = self.product_id.barcode or "-"

    def _compute_count_rfq_qty(self):
        PurchaseOrder = self.env['purchase.order']

        for data in self:
            qty_po = 0
            qty_received = 0
            po = PurchaseOrder.sudo().search([('x_fpb_id', '=', data.order_id.id)])
            if po:
                for po_data in po:
                    if po_data.state == 'purchase':
                        for detail in po_data.order_line:
                            if detail.product_id == data.product_id and detail.name == data.name:
                                qty_received += detail.qty_received
                                qty_po += detail.product_qty

            data.product_qty_receive = qty_received
            data.product_qty_po = qty_po


class CategoryFPB(models.Model):
    _name = "purchase.order.category.fpb"

    name = fields.Char('Name')
    code_category = fields.Char('Code Category', index=True, required=True, copy=False)
