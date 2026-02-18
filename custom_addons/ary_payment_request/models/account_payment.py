from odoo import models, fields, api, _
from odoo.exceptions import UserError


class AccountPaymentInherit(models.Model):
    _inherit = 'account.payment'

    x_payment_proof_number = fields.Char('Payment Proof Number')
    x_payment_request_number = fields.Char('Payment Request Number')

    # def action_post(self):
    #     res = super().action_post()


    check_amount_in_words = fields.Char(
        string="Amount in Words",
        store=True,
        compute='compute_counted',
    )
    # proof_number = fields.Char(
    #     string='proof_number',
    #     required=False)
    # requester = fields.Char(
    #     string='Requester',
    #     required=False)
    journal_type = fields.Selection(related='journal_id.type', string='Journal Type', store=True)


    def action_post(self):
        res = super().action_post()

        for record in self:
            payment_request = record.env['payment.request'].search([('name', '=', record.x_payment_request_number)])
            if payment_request:
                payment_request.state = "5"
                record.move_id.payment_request_id = payment_request.id

        return res


    @api.depends('payment_method_id', 'currency_id', 'amount')
    def compute_counted(self):
        for rec in self:
            blng = self.Terbilang(rec.amount)
            rp = " Rupiah"
            if blng == " ":
                blng = "Nol"

            rec.check_amount_in_words = str(blng + rp)


    def Terbilang(self, bil):
        angka = ("", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh",
                 "Delapan", "Sembilan", "Sepuluh", "Sebelas")
        Hasil = " "
        n = int(bil)
        if n >= 0 and n <= 11:
            Hasil = Hasil + angka[n]
        elif n < 20:
            Hasil = self.Terbilang(n % 10) + " belas"
        elif n < 100:
            Hasil = self.Terbilang(n / 10) + " Puluh" + self.Terbilang(n % 10)
        elif n < 200:
            Hasil = "Seratus" + self.Terbilang(n - 100)
        elif n < 1000:
            Hasil = self.Terbilang(n / 100) + " Ratus" + self.Terbilang(n % 100)
        elif n < 2000:
            Hasil = "Seribu" + self.Terbilang(n - 1000)
        elif n < 1000000:
            Hasil = self.Terbilang(n / 1000) + " Ribu" + self.Terbilang(n % 1000)
        elif n < 1000000000:
            Hasil = self.Terbilang(n / 1000000) + " Juta" + self.Terbilang(n % 1000000)
        else:
            Hasil = self.Terbilang(n / 1000000000) + " Milyar" + self.Terbilang(n % 1000000000)
        return Hasil