# -*- coding: utf-8 -*-
# Copyright 2021 PiP - IT
#   Afifi <akhmad.afifi@pancabudi.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models, _

class ResBankInherit(models.Model):
    _inherit = 'res.partner.bank'

    cabang = fields.Char(string='Cabang')
