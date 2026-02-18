# -*- coding: utf-8 -*-
from odoo import models, api, fields


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    restrict_role_ids = fields.Many2many('res.users.role')
