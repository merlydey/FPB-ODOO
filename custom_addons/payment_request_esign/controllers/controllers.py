# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import json

class DocuSealController(http.Controller):
    @http.route('/docuseal/webhook', type='json', auth='public', methods=['POST'])
    def webhook(self, **post):
        try:
            raw_data = request.httprequest.data.decode('utf-8')
            data = json.loads(raw_data)
            if data['event_type'] == 'form.completed':
                parameter = []
                parameter.append(('docuseal_id', '=', data['data']['id']))
                npp = http.request.env['payment.request'].sudo().search(parameter, order='id desc', limit=1)
                npp.button_approve()
                # npp.write({'state':3})
            elif data['event_type'] == 'form.declined':
                parameter = []
                parameter.append(('docuseal_id', '=', data['data']['id']))
                npp = http.request.env['payment.request'].sudo().search(parameter, order='id desc', limit=1)
                npp.button_cancel()
                # npp.write({'state':-1})
            print(data)
        except Exception as e:
            return "Error"
        return "Hello, world"
