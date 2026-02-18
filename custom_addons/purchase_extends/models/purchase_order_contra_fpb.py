from odoo import fields, models, api, _
from odoo.exceptions import AccessError, UserError, ValidationError


class ContraFPB(models.Model):
    _name = "purchase.order.contra.fpb"
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin']

    no_contra_fpb = fields.Char('Contra FPB Number', index=True, required=True, copy=False, default='New')
    date_contra_fpb = fields.Date('Contra FPB Date', default=fields.Date.context_today)
    fpb_id = fields.Many2one('purchase.order.fpb', string='FPB Number', readonly=True, tracking=True)
    po_id = fields.Many2one('purchase.order', string='PO Number', readonly=True, tracking=True)
    contra_details = fields.One2many('purchase.order.contra.fpb.details', 'contra_id', string='Contra Details',
                                     copy=True)
    replace_product_details = fields.One2many('purchase.order.contra.replace.product.fpb.details', 'replace_id',
                                              string='Replace Product Details', copy=True)
    note = fields.Text('Note')
    attachment = fields.Binary('Attachment')
    state = fields.Selection([
        ('1', 'Sent'),
        ('2', 'Accept'),
        ('0', 'Cancelled')
    ], string='Status', readonly=True, index=True, copy=False, default='1', tracking=True)

    @api.depends('no_contra_fpb')
    def name_get(self):
        result = []
        for record in self:
            name = record.no_contra_fpb

            result.append((record.id, name))

        return result

    @api.model
    def create(self, vals):
        if vals.get('no_contra_fpb', 'New') == 'New':
            seq_date = None
            if 'date_contra_fpb' in vals:
                seq_date = fields.Datetime.context_timestamp(self, fields.Datetime.to_datetime(vals['date_contra_fpb']))
            vals['no_contra_fpb'] = self.env['ir.sequence'].next_by_code('purchase.order.contra.fpb',
                                                                         sequence_date=seq_date) or '/'
        return super(ContraFPB, self).create(vals)

    def button_confirm(self):
        if not self.contra_details:
            raise ValidationError(_("Contra Details is empty\nPlease fill one detail or more"))

        contra_details = dict()
        not_valid_replaced_product = 0

        for record in self.contra_details:
            contra_details.update({record.contra_product_id.id: record.contra_product_id})

        for replace_product in self.replace_product_details:
            if not contra_details.get(replace_product.replaced_product_id.id):
                not_valid_replaced_product = not_valid_replaced_product + 1

        if not_valid_replaced_product > 0:
            raise ValidationError(_(
                "Replaced Product doesn't match with Contra Product\nPlease check your Replaced Product and fill with Contra Product"))

        for record in self.contra_details:
            for x in self.fpb_id.order_details:
                if record.contra_line_id.product_id == x.product_id and record.description == x.name:
                    x.contra_fpb_qty = -1 * record.contra_product_qty

                if x.product_qty + x.contra_fpb_qty == x.product_qty_receive:
                    if x.contra_fpb_qty != 0:
                        x.progress = 'close'
                    else:
                        x.progress = 'done'

        for replace_product in self.replace_product_details:
            fpb_detail = self.env['purchase.order.fpb.details'].search(
                [('product_id.id', '=', replace_product.replaced_product_id.id),
                 ('order_id.id', '=', replace_product.replace_id.fpb_id.id)])
            fpb_detail.is_replaced_product = True
            fpb_detail.progress = 'close'

            self.env['purchase.order.fpb.details'].create({
                'product_id': replace_product.replace_product_id.id,
                'product_qty': replace_product.replace_product_qty,
                'contra_fpb_qty': 0,
                'order_id': self.fpb_id.id,
                'to': "-",
                'progress': "waiting",
                'product_barcode': replace_product.replace_product_barcode,
                'product_uom': replace_product.replace_product_uom.id,
                'name': "-",
                'buyer_id': fpb_detail.buyer_id.id
            })

        self.write({'state': '2'})
        self.fpb_id.compute_last_state()

    def button_cancel(self):
        self.write({'state': '0'})


class ContraFPBDetail(models.Model):
    _name = "purchase.order.contra.fpb.details"

    contra_id = fields.Many2one('purchase.order.contra.fpb', string='Contra FPB', index=True, required=True,
                                ondelete='cascade')
    po_product_id = fields.One2many(string='Product Id', related='contra_id.po_id.order_line')
    fpb_detail_ids = fields.One2many(string='FPB Detail', related='contra_id.fpb_id.order_details')
    contra_product_qty = fields.Float(string='Contra Quantity', digits='Product Unit of Measure')
    contra_product_uom = fields.Many2one('uom.uom', string='Unit of Measure',
                                         domain="[('category_id', '=', contra_product_uom_category_id)]")
    contra_product_uom_category_id = fields.Many2one(related='contra_product_id.uom_id.category_id')
    contra_product_barcode = fields.Char(string='Barcode', readonly=True)
    contra_product_id = fields.Many2one('product.product', string='Contra Product', readonly=False, change_default=True)
    contra_line_id = fields.Many2one('purchase.order.fpb.details', string='Contra Line', readonly=False, change_default=True)
    description = fields.Char('Description')
    contra_note = fields.Char("Note")
    state = fields.Selection(related='contra_id.state', store=True, readonly=False)

    @api.onchange('contra_line_id')
    def onchange_contra_line_id(self):
        if not self.contra_line_id:
            uid = self._uid
            ResUser = self.env['res.users']
            admin = self.env.is_admin()
            user = ResUser.search([('id', '=', uid)])
            partner_id = user.partner_id.id

            # if admin:
            self.fpb_detail_ids = self.fpb_detail_ids.filtered(lambda x: (x.product_qty + x.contra_fpb_qty) != x.product_qty_receive).ids
            # else:
            #     self.fpb_detail_ids = self.fpb_detail_ids.filtered(lambda x: x.buyer_id.id == partner_id and (x.product_qty + x.contra_fpb_qty) != x.product_qty_receive).ids

            return

        self._contra_line_id_change()

    def _contra_line_id_change(self):
        if not self.contra_line_id:
            return

        self.contra_product_uom = self.contra_line_id.product_id.uom_po_id or self.contra_line_id.product_uom.id
        self.contra_product_barcode = self.contra_line_id.product_id.barcode or "-"
        self.description = self.contra_line_id.name

    @api.onchange('contra_product_qty')
    def onchange_contra_product_qty(self):
        if not self.contra_product_qty:
            return

        for record in self:
            po_map = {}
            fpb_map = {}

            # if self.contra_id.po_id:
            #     for po_details in record.contra_id.po_id.order_line:
            #         po_map.update({po_details.product_id.id: po_details.product_qty})
            #
            #     if po_map.get(record.contra_product_id.id) < record.contra_product_qty:
            #         raise ValidationError(_("Contra Qty can't be grater than PO Qty"))
            # else:
            for fpb_details in record.contra_id.fpb_id.order_details:
                fpb_map.update({fpb_details.product_id.id: (fpb_details.product_qty + fpb_details.contra_fpb_qty) - fpb_details.product_qty_receive})

            if fpb_map.get(record.contra_line_id.product_id.id) < record.contra_product_qty:
                raise ValidationError(_("Contra Qty can't be grater than FPB Qty"))


class ContraReplaceProductFPBDetail(models.Model):
    _name = "purchase.order.contra.replace.product.fpb.details"

    replace_id = fields.Many2one('purchase.order.contra.fpb', string='Contra FPB', index=True, required=True,
                                 ondelete='cascade')
    po_product_id = fields.One2many(string='Product Id', related='replace_id.po_id.order_line')
    replace_product_qty = fields.Float(string='Quantity', digits='Product Unit of Measure')
    replace_product_uom = fields.Many2one('uom.uom', string='Unit of Measure',
                                          domain="[('category_id', '=', replace_product_uom_category_id)]")
    replace_product_uom_category_id = fields.Many2one(related='replace_product_id.uom_id.category_id')
    replace_product_barcode = fields.Char(string='Barcode', readonly=True)
    replace_product_id = fields.Many2one('product.product', string='Replacement Products', readonly=False,
                                         change_default=True, required=True)
    replaced_product_id = fields.Many2one('product.product', string='Replaced Product', readonly=False,
                                          change_default=True, required=True)
    replace_note = fields.Char("Note")
    state = fields.Selection(related='replace_id.state', store=True, readonly=False)

    @api.onchange('replace_product_id')
    def onchange_replace_product_id(self):
        if not self.replace_product_id:
            return

        self._replace_product_id_change()

    @api.onchange('replaced_product_id')
    def onchange_contra_product_id(self):
        if not self.replaced_product_id:
            self.po_product_id = self.po_product_id.product_id.ids
            return

        for order_line in self.replace_id.po_id.order_line:
            if self.replaced_product_id.id == order_line.product_id.id:
                self.replace_product_qty = order_line.product_qty

    def _replace_product_id_change(self):
        if not self.replace_product_id:
            return

        self.replace_product_uom = self.replace_product_id.uom_po_id or self.replace_product_id.uom_id
        self.replace_product_barcode = self.replace_product_id.barcode or "-"
