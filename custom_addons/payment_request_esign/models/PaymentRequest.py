from odoo import fields, models
from docuseal import docuseal


class PaymentRequest(models.Model):
    _inherit = 'payment.request'

    docuseal_id = fields.Char(string='DocuSeal ID')

    def button_confirm(self):
        super(PaymentRequest, self).button_confirm()
        self.action_send_docuseal()

    def action_send_docuseal(self):
        if self.docuseal_id == False:
            docuseal.key = "Ap58rHkd8p3VbmaSSegPaxrF4K71nSZDP9keiXN9woH"
            docuseal.url = "http://192.168.9.29:3010/api"
            payment_type = 2  # contoh input

            payment_label = (
                "Transfer" if payment_type == 1 else
                "Cash" if payment_type == 2 else
                "Cek/Giro" if payment_type == 3 else
                "Unknown"
            )

            print(f"[{payment_type}] - {payment_label}")
            # self.created_id.email
            result = docuseal.create_submission({
                "template_id": 4,
                "send_email": True,
                "submitters": [
                    {
                        "role": "Pemohon",
                        "email": self.create_uid.email,
                        "values": {
                            "No NPP": self.name,
                            "Nama Perusahaan": self.partner_id.name,
                            "Alamat Perusahaan": self.partner_id.street,
                            "Cost Center": self.cost_center,
                            "Nominal": self.amount,
                            "Terbilang": self.counted,
                            "Pembayaran": self.payment_for,
                            "Dibayar Dengan": (
                                "Transfer" if self.payment_type == 1 else
                                "Tunai" if self.payment_type == 2 else
                                "Cek/Giro" if self.payment_type == 3 else
                                "Unknown"
                            ),
                            # "Tanggal Pembayaran": self.payment_date,
                            "Keterangan": ""
                        }
                    }
                ]
            })
            self.docuseal_id = result['submitters'][0]['id']