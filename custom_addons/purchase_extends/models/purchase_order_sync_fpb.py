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
import requests
import json
import odoo
import xlsxwriter
import tempfile
import io
import base64
from . import purchase_order_fpb
import logging
_logger = logging.getLogger(__name__)


class FormSyncFPB(models.Model):
    _name = "purchase.tmp.sync.fpb"
    _inherit = ['mail.thread']

    token = fields.Char('Token')
    department = fields.Char('Division')
    no_fpb = fields.Char('FPB Number')
    date_fpb = fields.Date('FPB Date', default=fields.Date.today())
    requester = fields.Char('Requester')
    order_details = fields.One2many('purchase.tmp.sync.fpb.details', 'order_id', string='Order Details',
                                    states={'reject': [('readonly', True)], 'confirm': [('readonly', True)]}, copy=True)
    sync = fields.Integer('Sync', default=1)
    category = fields.Many2one('purchase.order.category.fpb', string='Category')
    latest_approval = fields.Date(string='Latest Approval')

    @api.depends('no_fpb')
    def name_get(self):
        result = []
        for fpb in self:
            name = fpb.no_fpb

            result.append((fpb.id, name))
        return result

    @api.model
    def get_act_id(self):
        result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.act_purchase_sync_fpb')
        action_id = result['id']

        menu = self.env['ir.ui.menu'].search([('name', '=', 'Purchase')])
        res_company = self.env['res.company'].search([], order="id")
        company = ','.join(map(str, res_company.ids))
        return "/web#id=&action=" + str(
            action_id) + "&model=purchase.tmp.sync.fpb&view_type=form&cids=" + company + "&menu_id=" + str(menu.id)

    def button_sync_form(self):
        self.ensure_one()
        self.update({
            'sync': 1
        })
        result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.act_purchase_sync_fpb_form')

        if len(self) > 1:
            result['domain'] = [('x_fpb_id', '=', self.id)]
        elif len(self) == 1:
            res = self.env.ref('purchase_extends.purchase_sync_fpb_form', False)
            form_view = [(res and res.id or False, 'form')]
            if 'views' in result:
                result['views'] = form_view + [(state, view) for state, view in result['views'] if view != 'form']
            else:
                result['views'] = form_view
            result['res_id'] = self.id
        else:
            result = {'type': 'ir.actions.act_window_close'}

        return result

    def button_back_to_form(self):
        for record in self:
            record.write({
                'sync': 0
            })

    def button_sync_fpb(self):
        for record in self:
            if not record.token:
                raise odoo.exceptions.Warning('Invalid Field Barcode')
            params=self.env['ir.config_parameter'].sudo()
            base_url = params.get_param('purchase_extends.hris_url', default=False)
            if not base_url:
                raise odoo.exceptions.Warning('HRIS URL is not configured, please contact your administrator')
            if base_url:
                base_url = base_url.rstrip('/') + '/'
            try:
                response = requests.get(base_url + "request/code/" + record.token)
                data_json = response.json()
            except Exception as e:
                _logger.exception(e)
                raise ValidationError(_("Sync Unsuccessfully, please check connection in HRIS!"))

            if len(data_json) < 1:
                raise odoo.exceptions.Warning("Sorry, FPB Number not found"
                                              "\nPlease check your Token")

            value = data_json.get("latestApproval")

            if value is None:
                raise odoo.exceptions.Warning("Sorry, FPB Number not found"
                                              "\nPlease check your Token")
                                              
            latest_approval = datetime.strptime(data_json["latestApproval"].split('.')[0], '%Y-%m-%dT%H:%M:%S')
            data_fpb = data_json["request"]["data"]
            active_company_full = self.env.company.name
            fpb_company_type = data_fpb["company"].get("type")
            fpb_company_name = data_fpb["company"]["name"]
            fpb_company_full = f"{fpb_company_type} {fpb_company_name}" if fpb_company_type else fpb_company_name
            if active_company_full.lower() != fpb_company_full.lower():
                raise odoo.exceptions.Warning("Sync FPB untuk " + fpb_company_full + " ditolak karena settingan perusahaan Anda di-set untuk " + active_company_full)
            division = data_fpb["departmentName"]
            start_date = data_fpb["startDate"]
            num_fpb = data_fpb["requestNumber"]
            name_requester = data_json["request"]["requester"]["name"]
            record.order_details.search([('order_id', '=', record.id)]).unlink()

            id_fpb = record.env["purchase.order.fpb"].search([('no_fpb', 'ilike', num_fpb)]).id

            if id_fpb:
                model_id = self.env['ir.model']._get(purchase_order_fpb.PurchaseOrderFpb._name).id
                message = self.env['message.warning'].create({
                    'model_id': model_id,
                    'ref_id': record.id,
                    'message': "Sorry, FPB Number: " + num_fpb +
                               " has been created, you can't create the same number of FPB"
                               "\nPlease sync another FPB Number"
                })

                message.search([('id', '<', message.id)]).unlink()

                result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.act_warning_message_2')

                if len(message) > 1:
                    result['domain'] = [('id', '=', message.id)]
                elif len(message) == 1:
                    res = self.env.ref('purchase_extends.message_pop_up_wizard_2', False)
                    form_view = [(res and res.id or False, 'form')]
                    if 'views' in result:
                        result['views'] = form_view + [(state, view) for state, view in result['views'] if
                                                       view != 'form']
                    else:
                        result['views'] = form_view
                    result['res_id'] = message.id
                else:
                    result = {'type': 'ir.actions.act_window_close'}

                return result

            x = 0
            name_product = []
            for detail in data_fpb["items"]:
                if detail["finalQty"] < 1:
                    continue

                name = detail["name"]
                barcode = detail["barcode"]
                uom_id = detail["unitId"]
                product = self.env['product.product'].search([('barcode', '=', barcode)])

                if not product.id:
                    x += 1
                    name_product.append(str(x) + ". " + name)
                    continue

                record.order_details.create({
                    'product_id': product.id,
                    'product_qty': detail["finalQty"],
                    'name': detail["note"],
                    'to': detail["purpose"],
                    'product_barcode': product.barcode,
                    'product_uom': uom_id or product.uom_po_id.id,
                    'order_id': record.id
                })

            record.update({
                'department': division,
                'date_fpb': start_date,
                'requester': name_requester,
                'no_fpb': num_fpb,
                'latest_approval': latest_approval,
                'sync': 0
            })
            count = 0
            for attachment_url in data_json["request"]["data"]["attachments"]:
                url = attachment_url["data"]
                count += 1
                try:
                    attachment_response = requests.get(base_url + url)
                    if attachment_response.status_code == 200:
                        if attachment_response.content:
                            attach = dict()
                            attach['datas'] = base64.b64encode(attachment_response.content).decode('utf-8')
                            attach['res_id'] = record.id
                            attach['type'] = 'binary'
                            attach['name'] = 'attachment_' + str(count)
                            attach['res_model'] = 'purchase.tmp.sync.fpb'
                            self.env['ir.attachment'].create(attach)
                        else:
                            raise UserError(_("Attachments tidak ditemukan"))
                    else:
                        _logger.exception(attachment_response.json())
                        raise UserError(_("[%s] %s" % (attachment_response.status_code, attachment_response.json())))

                except Exception as e:
                    _logger.exception(e)
                    raise UserError(_(e))

            if x > 0 and len(name_product) > 0:
                s = "\n"

                message = self.env['message.warning'].create({
                    'message': "Product: \n" + s.join(
                        name_product) + "\nnot in Master Product, please input this product in to Master Product",
                    'ref_id': record.id
                })

                message.search([('id', '<', message.id)]).unlink()

                result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.act_warning_message')

                if len(message) > 1:
                    result['domain'] = [('id', '=', message.id)]
                elif len(message) == 1:
                    res = self.env.ref('purchase_extends.message_pop_up_wizard', False)
                    form_view = [(res and res.id or False, 'form')]
                    if 'views' in result:
                        result['views'] = form_view + [(state, view) for state, view in result['views'] if
                                                       view != 'form']
                    else:
                        result['views'] = form_view
                    result['res_id'] = message.id
                else:
                    result = {'type': 'ir.actions.act_window_close'}

                return result
            else:
                result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.act_purchase_sync_fpb_form')

                if len(record) > 1:
                    result['domain'] = [('id', '=', record.id)]
                elif len(record) == 1:
                    res = self.env.ref('purchase_extends.purchase_sync_fpb_form', False)
                    form_view = [(res and res.id or False, 'form')]
                    if 'views' in result:
                        result['views'] = form_view + [(state, view) for state, view in result['views'] if
                                                       view != 'form']
                    else:
                        result['views'] = form_view
                    result['res_id'] = record.id
                else:
                    result = {'type': 'ir.actions.act_window_close'}

                return result

    def button_cancel(self):
        for tmp in self:
            tmp.search([('id', '=', tmp.id)]).unlink()

        menu = self.env['ir.ui.menu'].search([('name', '=', 'Purchase')])
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
            'params': {'menu_id': menu.id},
        }

    def button_confirm(self):
        for tmp in self:
            if not tmp.order_details:
                raise ValidationError(_('Column Product is empty\nPlease fill one or more Product in Column Product!'))

            fpb = self.env['purchase.order.fpb'].search([('no_fpb', 'ilike', tmp.no_fpb)])

            if fpb.id:
                raise odoo.exceptions.Warning("Sorry, FPB Number: " + tmp.no_fpb +
                                              " has been created, you can't create the same number of FPB"
                                              "\nPlease sync another FPB Number")

            record = self.env['purchase.order.fpb'].create({
                'department': tmp.department,
                'date_fpb': tmp.date_fpb,
                'requester': tmp.requester,
                'no_fpb': tmp.no_fpb,
                'category': tmp.category.id,
                'latest_approval': tmp.latest_approval,
                'state': '2'
            })

            tmp_attachments = self.env['ir.attachment'].sudo().search(['&', ('res_model', '=', 'purchase.tmp.sync.fpb'), ('res_id', '=', tmp.id)])

            for tmp_attachment in tmp_attachments:
                new_attachment = dict()
                new_attachment['datas'] = tmp_attachment['datas']
                new_attachment['type'] = 'binary'
                new_attachment['name'] = tmp_attachment['name']
                new_attachment['res_model'] = 'purchase.order.fpb'
                new_attachment['res_id'] = record.id
                attachment_record = self.env['ir.attachment'].create(new_attachment)

            tmp_attachments.unlink()

            for detail in tmp.order_details:
                product = self.env['product.product'].search([('id', '=', detail.product_id.id)])
                record.order_details.create({
                    'product_id': detail.product_id.id,
                    'product_qty': detail.product_qty,
                    'name': detail.name,
                    'to': detail.to,
                    'product_barcode': product.barcode,
                    'product_uom': detail.product_uom.id or product.uom_po_id.id or product.uom_id.id,
                    'order_id': record.id
                })

            tmp.search([('id', '=', tmp.id)]).unlink()
            result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.purchase_fpb')

            if len(record) > 1:
                result['domain'] = [('id', '=', record.id)]
            elif len(record) == 1:
                res = self.env.ref('purchase_extends.purchase_order_fpb_form', False)
                form_view = [(res and res.id or False, 'form')]
                if 'views' in result:
                    result['views'] = form_view + [(state, view) for state, view in result['views'] if
                                                   view != 'form']
                else:
                    result['views'] = form_view
                result['res_id'] = record.id
            else:
                result = {'type': 'ir.actions.act_window_close'}

            return result


class FormSyncFPBDetails(models.Model):
    _name = "purchase.tmp.sync.fpb.details"

    name = fields.Text(string='Information')
    product_qty = fields.Float(string='Quantity', digits='Product Unit of Measure', required=True)
    product_uom = fields.Many2one('uom.uom', string='Unit of Measure',
                                  domain="[('category_id', '=', product_uom_category_id)]")
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id')
    product_barcode = fields.Char(string='Barcode', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', domain=[('purchase_ok', '=', True)],
                                 change_default=True, required=True)
    order_id = fields.Many2one('purchase.tmp.sync.fpb', string='Order Details', index=True, required=True,
                               ondelete='cascade')
    to = fields.Char("To", required=True)
