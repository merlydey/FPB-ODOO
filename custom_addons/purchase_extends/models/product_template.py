from odoo import fields, models, api


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    fpb_category_ids = fields.Many2many(
        comodel_name='purchase.order.category.fpb',
        string='Fpb Category')
