from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    docuseal_token = fields.Char(
        string="DocuSeal Token",
        help="DocuSeal Token.",
    )

    docuseal_api_url = fields.Char(
        string="DocuSeal API URL",
        help="API URL.",
    )

    payment_request_template_id = fields.Char(string="Payment Request Template ID")
