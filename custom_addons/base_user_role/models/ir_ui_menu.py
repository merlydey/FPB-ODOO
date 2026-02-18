# -*- coding: utf-8 -*-
from odoo import models, api, fields


class Menu(models.Model):
    _inherit = 'ir.ui.menu'

    restrict_role_ids = fields.Many2many('res.users.role')
