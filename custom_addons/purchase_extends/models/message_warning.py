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


class MessageWarning(models.Model):
    _name = "message.warning"

    message = fields.Text('Message', store=True, readonly=True)
    ref_id = fields.Integer('Ref Id')
    model_id = fields.Integer('Model Id')

    def button_cancel(self):
        menu = self.env['ir.ui.menu'].search([('name', '=', 'Purchase')])
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
            'params': {'menu_id': menu.id},
        }

    def button_continue(self):
        for record in self:
            result = self.env['ir.actions.act_window']._for_xml_id('purchase_extends.act_purchase_sync_fpb_form')

            if len(record) > 1:
                result['domain'] = [('id', '=', record.ref_id)]
            elif len(record) == 1:
                res = self.env.ref('purchase_extends.purchase_sync_fpb_form', False)
                form_view = [(res and res.id or False, 'form')]
                if 'views' in result:
                    result['views'] = form_view + [(state, view) for state, view in result['views'] if
                                                   view != 'form']
                else:
                    result['views'] = form_view
                result['res_id'] = record.ref_id
            else:
                result = {'type': 'ir.actions.act_window_close'}

            return result