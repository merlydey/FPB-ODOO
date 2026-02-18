from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = ['res.config.settings']

    required_buyer = fields.Boolean(string='Required Buyer', default=True,
                                    config_parameter='purchase_extends.required_buyer')

    hris_url = fields.Char(string='HRIS URL', default=True,
                              config_parameter='purchase_extends.hris_url')
