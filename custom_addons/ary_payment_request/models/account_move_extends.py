from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.models import BaseModel


class AccountMoveExtends(models.Model):
    _inherit = 'account.move'

    payment_request_id = fields.Many2one('payment.request', string='Payment Request', store=True)