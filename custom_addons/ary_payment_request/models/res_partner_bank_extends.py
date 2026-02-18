from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class Bank(models.Model):
    _inherit = 'res.partner.bank'

    def name_get(self):
        if self._context.get('display_bank_name'):
            res = []
            for record in self:
                res.append((record.id, record.bank_id.name + " - " + record.acc_number or record.acc_number))
            return res
        return super(Bank, self).name_get()
