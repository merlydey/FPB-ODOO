from odoo import models, fields

class ResUsers(models.Model):
    _inherit = 'res.users'

    fpb_category_ids = fields.Many2many(
        'purchase.order.category.fpb',
        string="Allowed FPB Categories"
    )
