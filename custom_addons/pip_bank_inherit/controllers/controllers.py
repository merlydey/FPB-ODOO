# -*- coding: utf-8 -*-
# from odoo import http


# class PipBankInherit(http.Controller):
#     @http.route('/pip_bank_inherit/pip_bank_inherit/', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/pip_bank_inherit/pip_bank_inherit/objects/', auth='public')
#     def list(self, **kw):
#         return http.request.render('pip_bank_inherit.listing', {
#             'root': '/pip_bank_inherit/pip_bank_inherit',
#             'objects': http.request.env['pip_bank_inherit.pip_bank_inherit'].search([]),
#         })

#     @http.route('/pip_bank_inherit/pip_bank_inherit/objects/<model("pip_bank_inherit.pip_bank_inherit"):obj>/', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('pip_bank_inherit.object', {
#             'object': obj
#         })
