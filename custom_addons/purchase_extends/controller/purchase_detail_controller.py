from odoo import http
from odoo.http import content_disposition, request
import io
import xlsxwriter
from datetime import datetime, time
import gc

class PurchaseDetailReportController(http.Controller):
    @http.route('/purchase/detail/report/<cid>',
                type='http', auth="user", csrf=False)
    def get_purchase_detail_report(self, cid=None, **kwargs):
        category = kwargs.get('category',None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('DAFTAR HARGA.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')

        cid = int(cid)

        parameter = []
        parameter.append(('company_id', '=', cid))
        parameter.append(('state','=',6))

        if category:
            category = list(category.replace("[", "").replace("]", "").split(","))
            parameter.append(('category.id', 'in', category))
        if start:
            parameter.append(('create_date', '>=', start))
        if end:
            parameter.append(('create_date', '<=', end))

        fpb = http.request.env['purchase.order.fpb'].sudo().search(parameter, order='id desc')
        purchase_order = []

        for record in fpb:
            obj = record.env['purchase.order'].search([('x_fpb_id', '=', record.id), ('state', '=', 'purchase')])

            if obj:
                for tmp in obj:
                    if tmp:
                        purchase_order.append(tmp)

        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Sheet1')
        worksheet.center_horizontally()

        tbl_header = workbook.add_format({'align': 'center', 'bold': True, 'border': 1})
        tbl_body_right = workbook.add_format({'align': 'right', 'border': 1})
        tbl_body = workbook.add_format({'border': 1})
        date_format = workbook.add_format({'num_format': 'mm/dd/yyyy', 'border': 1})

        # Set column width to fit data
        worksheet.set_column(0, 0, 30)  # no fpb
        worksheet.set_column(1, 1, 20)  # tgl fpb
        worksheet.set_column(2, 2, 50)  # kode barang
        worksheet.set_column(3, 3, 50)  # nama barang
        worksheet.set_column(4, 4, 30)  # no po
        worksheet.set_column(5, 5, 20)  # tgl po
        worksheet.set_column(6, 6, 50)  # div
        worksheet.set_column(7, 7, 40)  # supplier
        worksheet.set_column(8, 8, 8)  # qty
        worksheet.set_column(9, 9, 15)  # uom
        worksheet.set_column(10, 10, 20)  # harga
        worksheet.set_column(11, 11, 20)  # discount

        # Table header
        worksheet.write('A1', 'NO.FPB', tbl_header)
        worksheet.write('B1', 'TGL.FPB', tbl_header)
        worksheet.write('C1', 'KODE BARANG', tbl_header)
        worksheet.write('D1', 'NAMA BARANG', tbl_header)
        worksheet.write('E1', 'NO.PO', tbl_header)
        worksheet.write('F1', 'TGL.PO', tbl_header)
        worksheet.write('G1', 'DIV/CABANG', tbl_header)
        worksheet.write('H1', 'SUPPLIER', tbl_header)
        worksheet.write('I1', 'QTY', tbl_header)
        worksheet.write('J1', 'SAT', tbl_header)
        worksheet.write('K1', 'HARGA', tbl_header)
        worksheet.write('L1', 'DISCOUNT', tbl_header)

        # Table body
        row = 1
        for data in purchase_order:
            for item in data.order_line:
                discount = item.x_disc_amount + (item.x_disc_percentage * item.price_unit / 100)

                worksheet.write(row, 0, data.x_fpb_id.no_fpb, tbl_body)
                worksheet.write(row, 1, data.x_fpb_id.date_fpb, date_format)
                worksheet.write(row, 2, item.product_id.barcode, tbl_body)
                worksheet.write(row, 3, item.product_id.name, tbl_body)
                worksheet.write(row, 4, data.name, tbl_body)
                worksheet.write(row, 5, data.date_order, date_format)
                worksheet.write(row, 6, data.x_fpb_id.company_id.name, tbl_body)
                worksheet.write(row, 7, data.partner_id.name, tbl_body)
                worksheet.write(row, 8, item.product_qty, tbl_body_right)
                worksheet.write(row, 9, item.product_uom.name, tbl_body)
                worksheet.write(row, 10, item.price_unit, tbl_body_right)
                worksheet.write(row, 11, discount, tbl_body_right)

                row += 1

        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response

    @http.route('/purchase/yearly/report/<cid>', type='http', auth="user",
                csrf=False)
    def get_purchase_yearly_report(self, cid=None, **kwargs):
        category = kwargs.get('category',None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('REPORT YEARLY.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')

        cid = int(cid)

        parameter = []
        parameter.append(('company_id', '=', cid))

        if category:
            category = list(category.replace("[", "").replace("]", "").split(","))
            parameter.append(('category.id', 'in', category))
        if start:
            parameter.append(('create_date', '>=', start))
        if end:
            parameter.append(('create_date', '<=', end))

        fpb = http.request.env['purchase.order.fpb'].sudo().search(parameter, order='id desc')
        purchase_order = []

        for record in fpb:
            obj = record.env['purchase.order'].search([('x_fpb_id', '=', record.id)])

            if obj:
                for tmp in obj:
                    if tmp:
                        purchase_order.append(tmp)

        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Database')
        worksheet.center_horizontally()

        # Template set
        tbl_header = workbook.add_format({'align': 'center', 'bold': True, 'border': 1})
        tbl_body_right = workbook.add_format({'align': 'right', 'border': 1})
        tbl_body = workbook.add_format({'border': 1})
        date_format = workbook.add_format({'num_format': 'mm/dd/yyyy', 'border': 1})
        # Set column width to fit data
        worksheet.set_column(0, 0, 30)  # no fpb
        worksheet.set_column(1, 1, 20)  # tgl fpb
        worksheet.set_column(2, 1, 20)  # status fpb
        worksheet.set_column(3, 1, 20)  # buyer fpb
        worksheet.set_column(4, 2, 30)  # kode grup
        worksheet.set_column(5, 3, 40)  # nama grup
        worksheet.set_column(6, 4, 50)  # kode barang
        worksheet.set_column(7, 5, 50)  # nama barang
        worksheet.set_column(8, 6, 30)  # no po
        worksheet.set_column(9, 7, 20)  # tgl po
        worksheet.set_column(10, 8, 50)  # div
        worksheet.set_column(11, 9, 40)  # supplier
        worksheet.set_column(12, 10, 8)  # qty
        worksheet.set_column(13, 11, 15)  # uom
        worksheet.set_column(14, 12, 20)  # harga
        worksheet.set_column(15, 13, 20)  # total
        worksheet.set_column(16, 14, 20)  # discount

        # Table header
        worksheet.write('A1', 'NO.FPB', tbl_header)
        worksheet.write('B1', 'TGL.FPB', tbl_header)
        worksheet.write('C1', 'STATUS', tbl_header)
        worksheet.write('D1', 'PEMBELI', tbl_header)
        worksheet.write('E1', 'KODE GRUP', tbl_header)
        worksheet.write('F1', 'NAMA GRUP', tbl_header)
        worksheet.write('G1', 'KODE BARANG', tbl_header)
        worksheet.write('H1', 'NAMA BARANG', tbl_header)
        worksheet.write('I1', 'NO.PO', tbl_header)
        worksheet.write('J1', 'TGL.PO', tbl_header)
        worksheet.write('K1', 'DIV/CABANG', tbl_header)
        worksheet.write('L1', 'SUPPLIER', tbl_header)
        worksheet.write('M1', 'QTY', tbl_header)
        worksheet.write('N1', 'SAT', tbl_header)
        worksheet.write('O1', 'HARGA', tbl_header)
        worksheet.write('P1', 'TOTAL', tbl_header)
        worksheet.write('Q1', 'DISCOUNT', tbl_header)

        # Table body
        row = 1
        for data in purchase_order:
            for item in data.order_line:
                discount = item.x_disc_amount + (item.x_disc_percentage * item.price_unit / 100)
                total = item.price_unit * item.product_qty
                state = ""
                buyer_name = "-"

                for detailFpb in data.x_fpb_id.order_details:
                    if detailFpb.product_id.id == item.product_id.id:
                        buyer_name = detailFpb.buyer_id.name

                        if detailFpb.progress == "draft":
                            state = "Draft"
                        elif detailFpb.progress == "waiting":
                            state = "Waiting RFQ"
                        elif detailFpb.progress == "partial":
                            state = "Partial PO"
                        elif detailFpb.progress == "progress":
                            state = "In RFQ"
                        elif detailFpb.progress == "po":
                            state = "Purchase Order"
                        elif detailFpb.progress == "done":
                            state = "Done"
                        elif detailFpb.progress == "cancel":
                            state = "Cancel"
                        elif detailFpb.progress == "close":
                            state = "Close"
                        else:
                            state = "-"

                worksheet.write(row, 0, data.x_fpb_id.no_fpb, tbl_body)
                worksheet.write(row, 1, data.x_fpb_id.date_fpb, date_format)
                worksheet.write(row, 2, state, tbl_body)
                worksheet.write(row, 3, buyer_name, tbl_body)
                worksheet.write(row, 4, data.x_fpb_id.category.code_category, tbl_body)
                worksheet.write(row, 5, data.x_fpb_id.category.name, tbl_body)
                worksheet.write(row, 6, item.product_id.barcode, tbl_body)
                worksheet.write(row, 7, item.product_id.name, tbl_body)
                worksheet.write(row, 8, data.name, tbl_body)
                worksheet.write(row, 9, data.date_order, date_format)
                worksheet.write(row, 10, data.x_fpb_id.company_id.name, tbl_body)
                worksheet.write(row, 11, data.partner_id.name, tbl_body)
                worksheet.write(row, 12, item.product_qty, tbl_body_right)
                worksheet.write(row, 13, item.product_uom.name, tbl_body)
                worksheet.write(row, 14, item.price_unit, tbl_body_right)
                worksheet.write(row, 15, total, tbl_body_right)
                worksheet.write(row, 16, discount, tbl_body_right)

                row += 1

        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response

    @http.route(['/purchase/tracking/report/all/<all>/<cid>', '/purchase/tracking/report/all_category/<cid>/<start>/<end>',
                 '/purchase/tracking/report/<cid>'], type='http', auth="user",
                csrf=False)
    def get_purchase_tracking_report(self, all=None, cid=None, **kwargs):
        category = kwargs.get('category', None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('REPORT TRACKING FPB.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')

        cid = int(cid)

        parameter = []
        parameter.append(('company_id', '=', cid))

        if category:
            category = list(category.replace("[", "").replace("]", "").split(","))
            parameter.append(('category.id', 'in', category))
        if start:
            parameter.append(('create_date', '>=', start))
        if end:
            parameter.append(('create_date', '<=', end))

        fpb = http.request.env['purchase.order.fpb'].sudo().search(parameter, order='id desc')


        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Tracking FPB')
        worksheet.center_horizontally()

        # Template set
        tbl_header = workbook.add_format({'align': 'center', 'bold': True, 'border': 1})
        tbl_body_right = workbook.add_format({'align': 'right', 'border': 1})
        tbl_body = workbook.add_format({'border': 1})
        date_format = workbook.add_format({'num_format': 'mm/dd/yyyy', 'border': 1})

        # Set column width to fit data
        worksheet.set_column(0, 0, 30)  # no fpb
        worksheet.set_column(1, 1, 20)  # tgl fpb
        worksheet.set_column(2, 2, 20)  # status fpb
        worksheet.set_column(3, 3, 40)  # requester fpb
        worksheet.set_column(4, 4, 15)  # kode grup
        worksheet.set_column(5, 5, 40)  # nama grup
        worksheet.set_column(6, 6, 50)  # kode barang
        worksheet.set_column(7, 7, 50)  # nama barang
        worksheet.set_column(8, 8, 30)  # no po
        worksheet.set_column(9, 9, 20)  # tgl po
        worksheet.set_column(10, 10, 50)  # div
        worksheet.set_column(11, 11, 40)  # supplier
        worksheet.set_column(12, 12, 8)  # qty
        worksheet.set_column(13, 13, 15)  # uom
        worksheet.set_column(14, 14, 20)  # harga
        worksheet.set_column(15, 15, 20)  # total
        worksheet.set_column(16, 16, 30)  # no.lpb
        worksheet.set_column(17, 17, 20)  # no.lpb
        worksheet.set_column(18, 18, 8)  # qty.lpb
        worksheet.set_column(19, 19, 30)  # selisih.lpb
        worksheet.set_column(20, 20, 30)  # selisih.po
        worksheet.set_column(21, 21, 40)  # selisih.po

        # Table header
        worksheet.write('A1', 'NO.FPB', tbl_header)
        worksheet.write('B1', 'TGL.FPB', tbl_header)
        worksheet.write('C1', 'STATUS', tbl_header)
        worksheet.write('D1', 'PEMOHON', tbl_header)
        worksheet.write('E1', 'KODE GRUP', tbl_header)
        worksheet.write('F1', 'NAMA GRUP', tbl_header)
        worksheet.write('G1', 'KODE BARANG', tbl_header)
        worksheet.write('H1', 'NAMA BARANG', tbl_header)
        worksheet.write('I1', 'NO.PO', tbl_header)
        worksheet.write('J1', 'TGL.PO', tbl_header)
        worksheet.write('K1', 'DIV/CABANG', tbl_header)
        worksheet.write('L1', 'SUPPLIER', tbl_header)
        worksheet.write('M1', 'QTY', tbl_header)
        worksheet.write('N1', 'SAT', tbl_header)
        worksheet.write('O1', 'HARGA', tbl_header)
        worksheet.write('P1', 'TOTAL', tbl_header)
        worksheet.write('Q1', 'NO. LPB', tbl_header)
        worksheet.write('R1', 'TGL. LPB', tbl_header)
        worksheet.write('S1', 'QTY LPB', tbl_header)
        worksheet.write('T1', 'SELISIH HARI (TGL.LPB-FPB)', tbl_header)
        worksheet.write('U1', 'SELISIH HARI (TGL.PO-FPB)', tbl_header)
        worksheet.write('V1', 'BUYER', tbl_header)

        # Table body
        row = 1
        for record in fpb:
            requester = record.requester
            obj = record.env['purchase.order'].search([('x_fpb_id', '=', record.id)])

            for detailFpb in record.order_details:
                buyer_name = detailFpb.buyer_id.name
                state = ""
                in_po = False

                if detailFpb.progress == "draft":
                    state = "Draft"
                elif detailFpb.progress == "waiting":
                    state = "Waiting RFQ"
                elif detailFpb.progress == "partial":
                    state = "Partial PO"
                elif detailFpb.progress == "progress":
                    state = "In RFQ"
                elif detailFpb.progress == "po":
                    state = "Purchase Order"
                elif detailFpb.progress == "done":
                    state = "Done"
                elif detailFpb.progress == "cancel":
                    state = "Cancel"
                elif detailFpb.progress == "close":
                    state = "Close"
                else:
                    state = "-"

                if obj:
                    diff_po = 0

                    for data in obj:
                        if data.x_fpb_id.latest_approval:
                            diff_po = abs(data.date_order.date() - data.x_fpb_id.create_date.date()).days

                        if diff_po == 0:
                            diff_po = ""

                        for item in data.order_line:
                            if detailFpb.product_id == item.product_id and detailFpb.name == item.name:
                                total = item.price_unit * item.product_qty
                                qty_po = item.product_qty
                                uom_po = item.product_uom.name
                                price_po = item.price_unit

                                if item.move_ids:
                                    for move in item.move_ids:
                                        if move.state != 'done':
                                            worksheet.write(row, 0, data.x_fpb_id.no_fpb, tbl_body)
                                            worksheet.write(row, 1, data.x_fpb_id.create_date, date_format)
                                            worksheet.write(row, 2, state, tbl_body)
                                            worksheet.write(row, 3, requester, tbl_body)
                                            worksheet.write(row, 4, data.x_fpb_id.category.code_category, tbl_body)
                                            worksheet.write(row, 5, data.x_fpb_id.category.name, tbl_body)
                                            worksheet.write(row, 6, item.product_id.barcode, tbl_body)
                                            worksheet.write(row, 7, item.product_id.name, tbl_body)
                                            worksheet.write(row, 8, data.name, tbl_body)
                                            worksheet.write(row, 9, data.date_order, date_format)
                                            worksheet.write(row, 10, data.x_fpb_id.company_id.name, tbl_body)
                                            worksheet.write(row, 11, data.partner_id.name, tbl_body)
                                            worksheet.write(row, 12, qty_po, tbl_body_right)
                                            worksheet.write(row, 13, uom_po, tbl_body)
                                            worksheet.write(row, 14, price_po, tbl_body_right)
                                            worksheet.write(row, 15, total, tbl_body_right)
                                            worksheet.write(row, 16, '', tbl_body)
                                            worksheet.write(row, 17, '', tbl_body)
                                            worksheet.write(row, 18, '', tbl_body)
                                            worksheet.write(row, 19, '', tbl_body)
                                            worksheet.write(row, 20, '', tbl_body)
                                            worksheet.write(row, 21, buyer_name, tbl_body)

                                            row += 1
                                            in_po = True
                                        else:
                                            diff_lpb = 0
                                            diff_po = 0

                                            if data.x_fpb_id.latest_approval:
                                                diff_lpb = abs(move.date.date() - data.x_fpb_id.create_date.date()).days

                                            if diff_lpb == 0:
                                                diff_lpb = ""

                                            worksheet.write(row, 0, data.x_fpb_id.no_fpb, tbl_body)
                                            worksheet.write(row, 1, data.x_fpb_id.create_date, date_format)
                                            worksheet.write(row, 2, state, tbl_body)
                                            worksheet.write(row, 3, requester, tbl_body)
                                            worksheet.write(row, 4, data.x_fpb_id.category.code_category, tbl_body)
                                            worksheet.write(row, 5, data.x_fpb_id.category.name, tbl_body)
                                            worksheet.write(row, 6, item.product_id.barcode, tbl_body)
                                            worksheet.write(row, 7, item.product_id.name, tbl_body)
                                            worksheet.write(row, 8, data.name, tbl_body)
                                            worksheet.write(row, 9, data.date_order, date_format)
                                            worksheet.write(row, 10, data.x_fpb_id.company_id.name, tbl_body)
                                            worksheet.write(row, 11, data.partner_id.name, tbl_body)
                                            worksheet.write(row, 12, qty_po, tbl_body_right)
                                            worksheet.write(row, 13, uom_po, tbl_body)
                                            worksheet.write(row, 14, price_po, tbl_body_right)
                                            worksheet.write(row, 15, total, tbl_body_right)
                                            worksheet.write(row, 16, move.reference, tbl_body)
                                            worksheet.write(row, 17, move.date, date_format)
                                            worksheet.write(row, 18, move.product_uom_qty, tbl_body_right)
                                            worksheet.write(row, 19, diff_lpb, tbl_body_right)
                                            worksheet.write(row, 20, diff_po, tbl_body_right)
                                            worksheet.write(row, 21, buyer_name, tbl_body)

                                            row += 1
                                            in_po = True
                                else:
                                    worksheet.write(row, 0, data.x_fpb_id.no_fpb, tbl_body)
                                    worksheet.write(row, 1, data.x_fpb_id.create_date, date_format)
                                    worksheet.write(row, 2, state, tbl_body)
                                    worksheet.write(row, 3, requester, tbl_body)
                                    worksheet.write(row, 4, data.x_fpb_id.category.code_category, tbl_body)
                                    worksheet.write(row, 5, data.x_fpb_id.category.name, tbl_body)
                                    worksheet.write(row, 6, item.product_id.barcode, tbl_body)
                                    worksheet.write(row, 7, item.product_id.name, tbl_body)
                                    worksheet.write(row, 8, data.name, tbl_body)
                                    worksheet.write(row, 9, data.date_order, date_format)
                                    worksheet.write(row, 10, data.x_fpb_id.company_id.name, tbl_body)
                                    worksheet.write(row, 11, data.partner_id.name, tbl_body)
                                    worksheet.write(row, 12, qty_po, tbl_body_right)
                                    worksheet.write(row, 13, uom_po, tbl_body)
                                    worksheet.write(row, 14, price_po, tbl_body_right)
                                    worksheet.write(row, 15, total, tbl_body_right)
                                    worksheet.write(row, 16, '', tbl_body)
                                    worksheet.write(row, 17, '', tbl_body)
                                    worksheet.write(row, 18, '', tbl_body)
                                    worksheet.write(row, 19, '', tbl_body)
                                    worksheet.write(row, 20, '', tbl_body)
                                    worksheet.write(row, 21, buyer_name, tbl_body)

                                    row += 1
                                    in_po = True
                    if not in_po:
                        worksheet.write(row, 0, record.no_fpb, tbl_body)
                        worksheet.write(row, 1, record.create_date, date_format)
                        worksheet.write(row, 2, state, tbl_body)
                        worksheet.write(row, 3, record.requester, tbl_body)
                        worksheet.write(row, 4, record.category.code_category, tbl_body)
                        worksheet.write(row, 5, record.category.name, tbl_body)
                        worksheet.write(row, 6, detailFpb.product_id.barcode, tbl_body)
                        worksheet.write(row, 7, detailFpb.product_id.name, tbl_body)
                        worksheet.write(row, 8, '', tbl_body)
                        worksheet.write(row, 9, '', tbl_body)
                        worksheet.write(row, 10, '', tbl_body)
                        worksheet.write(row, 11, '', tbl_body)
                        worksheet.write(row, 12, '', tbl_body)
                        worksheet.write(row, 13, '', tbl_body)
                        worksheet.write(row, 14, '', tbl_body)
                        worksheet.write(row, 15, '', tbl_body)
                        worksheet.write(row, 16, '', tbl_body)
                        worksheet.write(row, 17, '', tbl_body)
                        worksheet.write(row, 18, '', tbl_body)
                        worksheet.write(row, 19, '', tbl_body)
                        worksheet.write(row, 20, '', tbl_body)
                        worksheet.write(row, 21, buyer_name, tbl_body)

                        row += 1
                else:
                    worksheet.write(row, 0, record.no_fpb, tbl_body)
                    worksheet.write(row, 1, record.create_date, date_format)
                    worksheet.write(row, 2, state, tbl_body)
                    worksheet.write(row, 3, record.requester, tbl_body)
                    worksheet.write(row, 4, record.category.code_category, tbl_body)
                    worksheet.write(row, 5, record.category.name, tbl_body)
                    worksheet.write(row, 6, detailFpb.product_id.barcode, tbl_body)
                    worksheet.write(row, 7, detailFpb.product_id.name, tbl_body)
                    worksheet.write(row, 8, '', tbl_body)
                    worksheet.write(row, 9, '', tbl_body)
                    worksheet.write(row, 10, '', tbl_body)
                    worksheet.write(row, 11, '', tbl_body)
                    worksheet.write(row, 12, '', tbl_body)
                    worksheet.write(row, 13, '', tbl_body)
                    worksheet.write(row, 14, '', tbl_body)
                    worksheet.write(row, 15, '', tbl_body)
                    worksheet.write(row, 16, '', tbl_body)
                    worksheet.write(row, 17, '', tbl_body)
                    worksheet.write(row, 18, '', tbl_body)
                    worksheet.write(row, 19, '', tbl_body)
                    worksheet.write(row, 20, '', tbl_body)
                    worksheet.write(row, 21, buyer_name, tbl_body)

                    row += 1

        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response

    @http.route('/purchase/tracking/payment/report/<cid>', type='http', auth="user",
        csrf=False)
    def get_purchase_tracking_payment_report(self, cid=None, **kwargs):
        category = kwargs.get('category',None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('REPORT TRACKING PAYMENT.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')

        cid = int(cid)

        parameter = []
        parameter.append(('company_id', '=', cid))

        if category:
            category = list(category.replace("[", "").replace("]", "").split(","))
            parameter.append(('category.id', 'in', category))
        if start:
            parameter.append(('create_date', '>=', start))
        if end:
            parameter.append(('create_date', '<=', end))

        fpb = http.request.env['purchase.order.fpb'].sudo().search(parameter, order='id desc')

        purchase_order = fpb.env['purchase.order'].search([('x_fpb_id', 'in', (fpb.ids)), ('state', '=', 'purchase'), ('company_id', '=', cid)],
                                                          order='id desc')
        vendor_name = set()
        for po in purchase_order:
            vendor_name.update({po.partner_id.name})

        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Tracking Payment')
        worksheet.center_horizontally()

        # Template set
        thousand2dec = workbook.add_format({'font_size': 9, 'num_format': 4})
        subthousand2dec = workbook.add_format({'font_size': 9, 'bold': True, 'num_format': 4})
        tbl_header = workbook.add_format({'font_size': 9, 'align': 'center', 'bold': True})
        tbl_sub_header = workbook.add_format({'font_size': 9, 'bold': True})
        tbl_body = workbook.add_format({'font_size': 9})
        date_format = workbook.add_format({'font_size': 9, 'num_format': 'mm/dd/yyyy'})

        # Set column width to fit data
        worksheet.set_column(0, 0, 20)  # no po
        worksheet.set_column(1, 1, 10)  # tgl po
        worksheet.set_column(2, 2, 12)  # nilai
        worksheet.set_column(3, 3, 15)  # no kontra
        worksheet.set_column(4, 4, 10)  # nilai kontra
        worksheet.set_column(5, 5, 12)  # ket kontra
        worksheet.set_column(6, 6, 15)  # no lpb
        worksheet.set_column(7, 7, 10)  # tgl lpb
        worksheet.set_column(8, 8, 15)  # no npp
        worksheet.set_column(9, 9, 10)  # tgl npp
        worksheet.set_column(10, 10, 12)  # nilai npp
        worksheet.set_column(11, 11, 10)  # no.u/m
        worksheet.set_column(12, 12, 10)  # tgl.u/m
        worksheet.set_column(13, 13, 10)  # nilai u/m
        worksheet.set_column(14, 14, 15)  # nomor bayar
        worksheet.set_column(15, 15, 10)  # tgl bayar
        worksheet.set_column(16, 16, 12)  # nilai bayar
        worksheet.set_column(17, 17, 40)  # uraian

        # Table header
        worksheet.write('A1', 'NO.PO', tbl_header)
        worksheet.write('B1', 'TGL.PO', tbl_header)
        worksheet.write('C1', 'NILAI PO', tbl_header)
        worksheet.write('D1', 'NO.KONTRA', tbl_header)
        worksheet.write('E1', 'NILAI KONTRA', tbl_header)
        worksheet.write('F1', 'KET.KONTRA', tbl_header)
        worksheet.write('G1', 'NO.LPB', tbl_header)
        worksheet.write('H1', 'TGL.LPB', tbl_header)
        worksheet.write('I1', 'NO.NPP', tbl_header)
        worksheet.write('J1', 'TGL.NPP', tbl_header)
        worksheet.write('K1', 'NILAI NPP', tbl_header)
        worksheet.write('L1', 'NO.U/M', tbl_header)
        worksheet.write('M1', 'TGL.U/M', tbl_header)
        worksheet.write('N1', 'NILAI U/M', tbl_header)
        worksheet.write('O1', 'NO.BAYAR', tbl_header)
        worksheet.write('P1', 'TGL.BAYAR', tbl_header)
        worksheet.write('Q1', 'NILAI BAYAR', tbl_header)
        worksheet.write('R1', 'URAIAN', tbl_header)

        # Table body
        row = 1
        for vendor in sorted(vendor_name):
            worksheet.write(row, 0, vendor, tbl_sub_header)
            row += 1

            totPo = 0
            totContra = 0
            totNpp = 0
            totPayment = 0
            map_npp = dict()
            map_kontra_picking = dict()
            map_payment = dict()

            for data in purchase_order:
                if vendor == data.partner_id.name:
                    list_stock_picking = data.env['stock.picking'].sudo().search(
                        [('origin', '=', data.name), ('state', '=', 'done')])

                    worksheet.write(row, 0, data.name, tbl_body)
                    worksheet.write(row, 1, data.date_order, date_format)
                    worksheet.write(row, 2, data.amount_total, thousand2dec)

                    totPo += data.amount_total

                    contra_name = ""
                    contra_amount = 0
                    contra_detail = []

                    contra_fpb = data.env['purchase.order.contra.fpb'].sudo().search(
                        [('po_id', '=', data.id)])

                    if contra_fpb:
                        for contra in contra_fpb:
                            if contra.state != "2":
                                continue

                            contra_name = contra.no_contra_fpb

                            for detail_contra in contra.contra_details:
                                for item in data.order_line:
                                    if detail_contra.contra_product_id == item.product_id:
                                        amount_picking = item.price_unit * detail_contra.contra_product_qty
                                        tax_amount = 0

                                        for tax in item.taxes_id:
                                            tax_amount += tax.amount * amount_picking / 100

                                        amount_picking = amount_picking + tax_amount
                                        contra_amount += -1 * amount_picking

                                contra_detail.append(detail_contra.contra_product_id.name + " @" + str(
                                    detail_contra.contra_product_qty) + " " + detail_contra.contra_product_id.uom_id.name)

                            map_kontra_picking.update({contra_name: contra_amount})

                            worksheet.write(row, 3, contra_name, tbl_body)
                            worksheet.write(row, 4, contra_amount, thousand2dec)
                            worksheet.write(row, 5, "; ".join(contra_detail), thousand2dec)

                    for stock_picking in list_stock_picking:
                        note = []

                        for details in stock_picking.move_lines:
                            for item in data.order_line:
                                if details.product_id == item.product_id:
                                    if details.quantity_done == 0:
                                        continue
                                    note.append(item.product_id.name + " @" + str(
                                        details.quantity_done) + " " + item.product_id.uom_id.name)

                        worksheet.write(row, 6, stock_picking.name, tbl_body)
                        worksheet.write(row, 7, stock_picking.date, date_format)

                        npp_list = stock_picking.env['payment.request'].sudo().search(
                            [('picking_number', 'like', '%' + stock_picking.name + '%'),
                             ('state', 'in', ("2", "3", "4"))])

                        if len(npp_list) == 0:
                            worksheet.write(row, 10, 0, thousand2dec)
                            worksheet.write(row, 13, 0, thousand2dec)
                            worksheet.write(row, 16, 0, thousand2dec)
                            worksheet.write(row, 17, "; ".join(note), tbl_body)
                            row += 1

                        for npp in npp_list:
                            payment_proof_number = []
                            payment_date = []
                            payment_amount = 0

                            if not map_npp.get(npp.id):
                                account_payment = npp.env['account.payment'].sudo().search(
                                    [('x_payment_request_number', '=', npp.name)])

                                for acc in account_payment:
                                    payment_proof_number.append(acc.x_payment_proof_number)
                                    payment_date.append(datetime.strftime(acc.date, '%m/%d/%Y'))
                                    payment_amount += acc.amount

                                    if not map_payment.get(acc.x_payment_proof_number):
                                        map_payment.update({acc.x_payment_proof_number: acc.amount})
                                    else:
                                        map_payment.update({acc.x_payment_proof_number: acc.amount + map_payment.get(acc.x_payment_proof_number)})

                                worksheet.write(row, 8, npp.name, tbl_body)
                                worksheet.write(row, 9, npp.payment_date, date_format)
                                worksheet.write(row, 10, npp.amount, thousand2dec)
                                worksheet.write(row, 11, "", tbl_body)
                                worksheet.write(row, 12, "", date_format)
                                worksheet.write(row, 13, 0, thousand2dec)
                                worksheet.write(row, 14, ", ".join(payment_proof_number), tbl_body)
                                worksheet.write(row, 15, ", ".join(payment_date), tbl_body)
                                worksheet.write(row, 16, payment_amount, thousand2dec)
                                map_npp.update({npp.id: npp.amount})

                            worksheet.write(row, 17, "; ".join(note), tbl_body)

                            row += 1
            row += 1

            for npp_amount in map_npp:
                totNpp += map_npp.get(npp_amount)

            for contra_data in map_kontra_picking:
                totContra += map_kontra_picking.get(contra_data)

            for payment in map_payment:
                totPayment += map_payment.get(payment)

            worksheet.write(row, 2, totPo, subthousand2dec)
            worksheet.write(row, 5, totContra, subthousand2dec)
            worksheet.write(row, 10, totNpp, subthousand2dec)
            worksheet.write(row, 13, 0, subthousand2dec)
            worksheet.write(row, 16, totPayment, subthousand2dec)
            row += 2

        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response

    @http.route('/purchase/tracking/payment2/report/<cid>', type='http', auth="user",
        csrf=False)
    def get_purchase_tracking_payment2_report(self, cid=None, **kwargs):
        category = kwargs.get('category',None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('REPORT TRACKING PAYMENT2.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')

        cid = int(cid)

        parameter = []
        parameter.append(('company_id','=',cid))

        if category:
            category = list(category.replace("[", "").replace("]", "").split(","))
            parameter.append(('category.id', 'in', category))
        if start:
            parameter.append(('create_date', '>=', start))
        if end:
            parameter.append(('create_date','<=', end))

        fpb = http.request.env['purchase.order.fpb'].sudo().search(parameter, order='id desc')

        purchase_order = fpb.env['purchase.order'].search(
            [('x_fpb_id', 'in', (fpb.ids)), ('state', '=', 'purchase'), ('company_id', '=', cid)],
            order='id desc')
        vendor_name = set()

        for po in purchase_order:
            vendor_name.update({po.partner_id.name})

        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Tracking Payment')
        worksheet.center_horizontally()

        # Template set
        thousand2dec = workbook.add_format({'font_size': 9, 'num_format': 4})
        subthousand2dec = workbook.add_format({'font_size': 9, 'bold': True, 'num_format': 4})
        tbl_header = workbook.add_format({'font_size': 9, 'align': 'center', 'bold': True})
        tbl_sub_header = workbook.add_format({'font_size': 9, 'bold': True})
        tbl_body = workbook.add_format({'font_size': 9})
        date_format = workbook.add_format({'font_size': 9, 'num_format': 'mm/dd/yyyy'})

        # Set column width to fit data
        worksheet.set_column(0, 0, 20)  # no po
        worksheet.set_column(1, 1, 10)  # tgl po
        worksheet.set_column(2, 2, 12)  # nilai
        worksheet.set_column(3, 3, 15)  # no kontra
        worksheet.set_column(4, 4, 10)  # nilai kontra
        worksheet.set_column(5, 5, 12)  # ket kontra
        worksheet.set_column(6, 6, 15)  # no lpb
        worksheet.set_column(7, 7, 10)  # tgl lpb
        worksheet.set_column(8, 8, 15)  # no npp
        worksheet.set_column(9, 9, 10)  # tgl npp
        worksheet.set_column(10, 10, 12)  # nilai npp
        worksheet.set_column(11, 11, 10)  # no.u/m
        worksheet.set_column(12, 12, 10)  # tgl.u/m
        worksheet.set_column(13, 13, 10)  # nilai u/m
        worksheet.set_column(14, 14, 15)  # nomor bayar
        worksheet.set_column(15, 15, 10)  # tgl bayar
        worksheet.set_column(16, 16, 12)  # nilai bayar
        worksheet.set_column(17, 17, 40)  # uraian

        # Table header
        worksheet.write('A1', 'NO.PO', tbl_header)
        worksheet.write('B1', 'TGL.PO', tbl_header)
        worksheet.write('C1', 'NILAI PO', tbl_header)
        worksheet.write('D1', 'NO.INVOICE/DP', tbl_header)
        worksheet.write('E1', 'TGL.INVOICE/DP', tbl_header)
        worksheet.write('F1', 'NILAI INVOICE/DP', tbl_header)
        worksheet.write('G1', 'NO.NPP', tbl_header)
        worksheet.write('H1', 'TGL.NPP', tbl_header)
        worksheet.write('I1', 'NILAI NPP', tbl_header)
        worksheet.write('J1', 'NO.BAYAR', tbl_header)
        worksheet.write('K1', 'TGL.BAYAR', tbl_header)
        worksheet.write('L1', 'NILAI BAYAR', tbl_header)
        worksheet.write('M1', 'NILAI OUTSTANDING', tbl_header)

        # Table body
        row = 1
        for vendor in sorted(vendor_name):
            worksheet.write(row, 0, vendor, tbl_sub_header)
            row += 1

            totPo = 0
            totInvoice = 0
            totNpp = 0
            totPayment = 0

            for data in purchase_order:
                if vendor == data.partner_id.name:
                    worksheet.write(row, 0, data.name, tbl_body)
                    worksheet.write(row, 1, data.date_order, date_format)
                    worksheet.write(row, 2, data.amount_total, thousand2dec)
                    totPo += data.amount_total
                    outstanding = data.amount_total

                    account_move_list = data.env['account.move'].sudo().search([('invoice_origin', '=', data.name), ('state', '=', 'posted')], order='create_date ASC')
                    if len(account_move_list) == 0:
                        row +=1
                    for am in account_move_list:
                        worksheet.write(row, 3, am.name, tbl_body)
                        worksheet.write(row, 4, am.date, date_format)
                        worksheet.write(row, 5, am.amount_total, thousand2dec)
                        totInvoice+=am.amount_total

                        prl_list = data.env['payment.request.line'].sudo().search([('vendor_bill_id','=',am.id),('payment_request_id.state','=',4)], order='create_date ASC')
                        if len(prl_list) == 0:
                            row += 1
                        for prl in prl_list:
                            worksheet.write(row, 6, prl.payment_request_id.name, tbl_body)
                            worksheet.write(row, 7, prl.payment_request_id.date, date_format)
                            worksheet.write(row, 8, prl.payment, thousand2dec)

                            totNpp += prl.payment
                            match = []
                            for x in am.line_ids:
                                if x.matching_number:
                                    match.append(x.matching_number)
                            ap_list = data.env['account.payment'].sudo().search([('x_payment_request_number', '=', prl.payment_request_id.name),('move_id.line_ids.matching_number','in',match)],order='create_date ASC')
                            if len(ap_list) == 0:
                                row += 1
                            for ap in ap_list:
                                outstanding -= ap.amount
                                worksheet.write(row, 9, ap.move_id.name, tbl_body)
                                worksheet.write(row, 10, ap.move_id.date, date_format)
                                worksheet.write(row, 11, ap.amount, thousand2dec)
                                worksheet.write(row, 12, outstanding, thousand2dec)
                                totPayment += ap.amount
                                row +=1
            worksheet.write(row, 2, totPo, subthousand2dec)
            worksheet.write(row, 5, totInvoice, subthousand2dec)
            worksheet.write(row, 8, totNpp, subthousand2dec)
            worksheet.write(row, 11, totPayment, subthousand2dec)
            # worksheet.write(row, 12, totPayment, subthousand2dec)
            row += 2

        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response

    @http.route(['/inventory', '/inventory/<fpb>'], type="http", auth="none", methods=["GET"], csrf=False)
    def get_inventory(self, fpb=None, **payload):
        domain = [('purchase_ok', '=', True), ('product_tmpl_id.active', '!=', False)]

        if fpb:
            ids = [int(fpb)]
            domain.append(('fpb_category_ids', 'in', (ids)))

        products = http.request.env['product.product'].sudo().search(domain)
        body = []
        headers = {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': "*",
            'Access-Control-Allow-Methods': "GET"
        }

        for product in products:
            body.append({
                'id': product.id,
                'name': product.name,
                'barcode': product.barcode,
                'uom_id': product.uom_po_id.id,
                'uom_name': product.uom_po_id.name
            })

        return http.Response(http.json.dumps(body), headers=headers, status=200)

    @http.route(['/fpb/inventory/'], type="http", auth="none", methods=["GET"], csrf=False)
    def get_inventory(self, **payload):
        domain = [('purchase_ok', '=', True), ('product_tmpl_id.active', '!=', False)]
        category_param = payload.get('categories')
        category_ids = []
        if category_param:
            category_ids = [int(x) for x in category_param.split(',') if x.isdigit()]
            domain.append(('fpb_category_ids', 'in', (category_ids)))

        products = http.request.env['product.product'].sudo().search(domain)
        body = []
        headers = {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': "*",
            'Access-Control-Allow-Methods': "GET"
        }

        for product in products:
            body.append({
                'id': product.id,
                'name': product.name,
                'barcode': product.barcode,
                'uom_id': product.uom_po_id.id,
                'uom_name': product.uom_po_id.name
            })

        return http.Response(http.json.dumps(body), headers=headers, status=200)

    @http.route('/uom', type="http", auth="none", methods=["GET"], csrf=False)
    def get_uom(self, **payload):
        list_uom = http.request.env['uom.uom'].sudo().search([])
        body = []
        headers = {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': "*",
            'Access-Control-Allow-Methods': "GET"
        }

        for uom in list_uom:
            body.append({
                'id': uom.id,
                'name': uom.name
            })

        return http.Response(http.json.dumps(body), headers=headers, status=200)

    @http.route('/fpb/category', type="http", auth="none", methods=["GET"], csrf=False)
    def get_uom(self, **payload):
        list_fpb_category = http.request.env['purchase.order.category.fpb'].sudo().search([])
        body = []
        headers = {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': "*",
            'Access-Control-Allow-Methods': "GET"
        }

        for fpb_category in list_fpb_category:
            body.append({
                'id': fpb_category.id,
                'name': fpb_category.name
            })

        return http.Response(http.json.dumps(body), headers=headers, status=200)

    @http.route('/invoice/detail/report/<cid>',
                type='http', auth="user", csrf=False)
    def get_invoice_detail_report(self, cid=None, **kwargs):
        category = kwargs.get('category',None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('Invoice Detail.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')
            start_str = start.strftime("%d %B %Y")

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')
            end_str = end.strftime("%d %B %Y")


        cid = int(cid)
        filter = [('state', '=', 'posted'),('move_type','=','in_invoice'), ('company_id', '=', cid)]

        cid = int(cid)

        if category:
            category = list(category.replace("[", "").replace("]", "").split(","))
            filter.append(('category.id', 'in', category))
        if start:
            filter.append(('invoice_date', '>=', start))
        if end:
            filter.append(('invoice_date', '<=', end))

        am = http.request.env['account.move'].sudo().search(filter)

        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Sheet1')
        worksheet.center_horizontally()

        # Template set

        tbl_header = workbook.add_format({'align': 'center', 'bold': True, 'border': 1})
        header = workbook.add_format({'align': 'left', 'bold': True})

        tbl_body = workbook.add_format({'border': 1})
        date_format = workbook.add_format({'num_format': 'dd mmm yyyy', 'border': 1})
        currency_format = workbook.add_format({'num_format': '#,##0', 'align': 'right','border': 1})


        # Set column width to fit data
        worksheet.set_column(0, 0, 30)  # no fpb
        worksheet.set_column(1, 1, 15)  # tgl fpb
        worksheet.set_column(2, 2, 20)  # kode barang
        worksheet.set_column(3, 3, 50)  # nama barang
        worksheet.set_column(4, 4, 20)  # no po
        worksheet.set_column(5, 5, 15)  # tgl po
        worksheet.set_column(6, 6, 25)  # no lpb
        worksheet.set_column(7, 7, 15)  # tgl lpb
        worksheet.set_column(8, 8, 25)  # no inv
        worksheet.set_column(9, 9, 15)  # tgl inv
        worksheet.set_column(10, 10, 25)  # no npp
        worksheet.set_column(11, 11, 15)  # tgl npp
        worksheet.set_column(12, 12, 25)  # no payment
        worksheet.set_column(13, 13, 15)  # tgl payment
        worksheet.set_column(14, 14, 30)  # div
        worksheet.set_column(15, 15, 25)  # supplier
        worksheet.set_column(16, 16, 10)  # qty
        worksheet.set_column(17, 17, 10)  # sat
        worksheet.set_column(18, 18, 15)  # harga
        worksheet.set_column(19, 19, 15)  # discount
        worksheet.set_column(20, 20, 15)  # dpp
        worksheet.set_column(21, 21, 15)  # ppn
        worksheet.set_column(22, 22, 15)  # total
        worksheet.set_column(23, 23, 15)  # total

        worksheet.merge_range('A1:C1', request.env.company.name, header)
        worksheet.merge_range('A2:C2', 'Laporan Invoice Detail', header)
        worksheet.merge_range('A3:C3', f'Periode : {start_str} s/d {end_str}', header)

        # Table header
        worksheet.write('A4', 'NO.FPB', tbl_header)
        worksheet.write('B4', 'TGL.FPB', tbl_header)
        worksheet.write('C4', 'KODE BARANG', tbl_header)
        worksheet.write('D4', 'NAMA BARANG', tbl_header)
        worksheet.write('E4', 'NO.PO', tbl_header)
        worksheet.write('F4', 'TGL.PO', tbl_header)
        worksheet.write('G4', 'NO.LPB', tbl_header)
        worksheet.write('H4', 'TGL.LPB', tbl_header)
        worksheet.write('I4', 'NO.INV', tbl_header)
        worksheet.write('J4', 'TGL.INV', tbl_header)
        worksheet.write('K4', 'NO.NPP', tbl_header)
        worksheet.write('L4', 'TGL.NPP', tbl_header)
        worksheet.write('M4', 'NO.PEMBAYARAN', tbl_header)
        worksheet.write('N4', 'TGL.PEMBAYARAN', tbl_header)
        worksheet.write('O4', 'DIV/CABANG', tbl_header)
        worksheet.write('P4', 'SUPPLIER', tbl_header)
        worksheet.write('Q4', 'QTY', tbl_header)
        worksheet.write('R4', 'SAT', tbl_header)
        worksheet.write('S4', 'HARGA', tbl_header)
        worksheet.write('T4', 'DISCOUNT', tbl_header)
        worksheet.write('U4', 'DPP', tbl_header)
        worksheet.write('V4', 'PPN', tbl_header)
        worksheet.write('W4', 'PPH', tbl_header)
        worksheet.write('X4', 'TOTAL PEMBELIAN', tbl_header)

        # Table body
        row = 4
        for data in am:
            for invoice_line in data.invoice_line_ids:
                ppn = 0
                pph = 0
                item = invoice_line.purchase_line_id
                if item:
                    for tax in invoice_line.tax_ids:
                        if (tax.tax_group_id.display_name == 'PPN'):
                            if (tax.price_include == False):
                                ppn += (tax.amount * invoice_line.price_subtotal)/100
                        elif (tax.tax_group_id.display_name == 'PPH'):
                            if (tax.price_include == False):
                                pph += (tax.amount * invoice_line.price_subtotal)/100
                    tax = invoice_line.price_total - invoice_line.price_subtotal+ invoice_line.discount
                    po = item.order_id
                    pick = po.picking_ids[0]
                    payment_name = ""
                    payment_date = None
                    payment_request_name = ""
                    payment_request_date = None

                    filter_prl = [('vendor_bill_id', '=', data.id)]

                    prl = http.request.env['payment.request.line'].sudo().search(filter_prl)
                    if len(prl) > 0:
                        payment_request_name = prl[0].payment_request_id.name
                        payment_request_date = prl[0].payment_request_id.date

                    filter_payment = [('x_payment_request_number', '=', payment_request_name)]
                    payment = http.request.env['account.payment'].sudo().search(filter_payment)
                    if len(payment) > 0:
                        payment_name = payment[0].x_payment_proof_number
                        payment_date = payment[0].date

                    if data.amount_total == 0:
                        payment_date = data.invoice_date

                    worksheet.write(row, 0, po.x_fpb_id.no_fpb, tbl_body)
                    worksheet.write(row, 1, po.x_fpb_id.date_fpb, date_format)
                    worksheet.write(row, 2, invoice_line.product_id.barcode, tbl_body)
                    worksheet.write(row, 3, invoice_line.product_id.name, tbl_body)
                    worksheet.write(row, 4, po.name, tbl_body)
                    worksheet.write(row, 5, po.date_order, date_format)
                    worksheet.write(row, 6, pick.name, tbl_body)
                    worksheet.write(row, 7, pick.date, date_format)
                    worksheet.write(row, 8, invoice_line.move_name, tbl_body)
                    worksheet.write(row, 9, invoice_line.move_id.invoice_date, date_format)
                    worksheet.write(row, 10, payment_request_name, tbl_body)
                    worksheet.write(row, 11, payment_request_date, date_format)
                    worksheet.write(row, 12, payment_name, tbl_body)
                    worksheet.write(row, 13, payment_date, date_format)
                    worksheet.write(row, 14, str(po.x_fpb_id.department), tbl_body)
                    worksheet.write(row, 15, po.partner_id.name, tbl_body)
                    if invoice_line.product_id.name == 'Purchase Deposit':
                        worksheet.write(row, 16, "", tbl_body)
                        worksheet.write(row, 17, "", tbl_body)
                        worksheet.write(row, 18, "", tbl_body)
                        worksheet.write(row, 19, "", tbl_body)
                        worksheet.write(row, 20, "", tbl_body)
                        worksheet.write(row, 21, "", tbl_body)
                        worksheet.write(row, 22, "", tbl_body)
                        worksheet.write(row, 23, "", tbl_body)
                    else:
                        worksheet.write(row, 16, invoice_line.quantity,currency_format)
                        worksheet.write(row, 17, invoice_line.product_uom_id.name, tbl_body)
                        worksheet.write(row, 18, invoice_line.price_unit,currency_format)
                        worksheet.write(row, 19, invoice_line.discount, currency_format)
                        worksheet.write(row, 20, invoice_line.price_subtotal,currency_format)
                        worksheet.write(row, 21, ppn,currency_format)
                        worksheet.write(row, 22, pph,currency_format)
                        worksheet.write(row, 23, invoice_line.price_total,currency_format)

                    row += 1
        worksheet.write_formula(row, 16, f'=SUM(Q{5}:Q{row})', currency_format)
        worksheet.write_formula(row, 20, f'=SUM(U{5}:U{row})', currency_format)
        worksheet.write_formula(row, 21, f'=SUM(V{5}:V{row})', currency_format)
        worksheet.write_formula(row, 22, f'=SUM(W{5}:W{row})', currency_format)
        worksheet.write_formula(row, 23, f'=SUM(X{5}:X{row})', currency_format)
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response


    @http.route('/payment/detail/report/<cid>',
                type='http', auth="user", csrf=False)
    def get_payment_detail_report(self, cid=None, **kwargs):
        category = kwargs.get('category',None)
        start = kwargs.get('start', None)
        end = kwargs.get('end', None)
        response = request.make_response(
            None,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', content_disposition('Payment Detail.xlsx'))
            ]
        )

        if start:
            start = datetime.strptime(start, '%Y-%m-%d')
            start_str = start.strftime("%d %B %Y")

        if end:
            end = datetime.strptime(end + " 23:59:59", '%Y-%m-%d %H:%M:%S')
            end_str = end.strftime("%d %B %Y")


        cid = int(cid)
        filter = []#[('state', '=', 'posted'),('move_type','=','in_invoice'), ('company_id', '=', cid)]

        cid = int(cid)

        if start:
            filter.append(('payment_date','>=', start))
        if end:
            filter.append(('payment_date', '<=', end))

        prs = http.request.env['payment.request'].sudo().search(filter)

        am = prs.mapped("payment_request_line.vendor_bill_id")
        am = am.filtered(lambda m: m.state == 'posted'
                                   and m.move_type == 'in_invoice'
                                   and m.company_id.id == cid)

        filter = [('amount_total','=',0),('company_id','=',cid),('state','=','posted'),('move_type','=','posted')]
        if start:
            filter.append(('invoice_date', '>=', start))
        if end:
            filter.append(('invoice_date', '<=', end))
        am_extend = http.request.env['account.move'].sudo().search(filter)
        am = sorted(am |am_extend, key=lambda x: x["invoice_date"])

        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet('%s' % 'Sheet1')
        worksheet.center_horizontally()

        # Template set

        tbl_header = workbook.add_format({'align': 'center', 'bold': True, 'border': 1})
        header = workbook.add_format({'align': 'left', 'bold': True})

        tbl_body = workbook.add_format({'border': 1})
        date_format = workbook.add_format({'num_format': 'dd mmm yyyy', 'border': 1})
        currency_format = workbook.add_format({'num_format': '#,##0', 'align': 'right','border': 1})


        # Set column width to fit data
        worksheet.set_column(0, 0, 30)  # no fpb
        worksheet.set_column(1, 1, 15)  # tgl fpb
        worksheet.set_column(2, 2, 20)  # kode barang
        worksheet.set_column(3, 3, 50)  # nama barang
        worksheet.set_column(4, 4, 20)  # no po
        worksheet.set_column(5, 5, 15)  # tgl po
        worksheet.set_column(6, 6, 25)  # no lpb
        worksheet.set_column(7, 7, 15)  # tgl lpb
        worksheet.set_column(8, 8, 25)  # no inv
        worksheet.set_column(9, 9, 15)  # tgl inv
        worksheet.set_column(10, 10, 25)  # no npp
        worksheet.set_column(11, 11, 15)  # tgl npp
        worksheet.set_column(12, 12, 25)  # no payment
        worksheet.set_column(13, 13, 15)  # tgl payment
        worksheet.set_column(14, 14, 30)  # div
        worksheet.set_column(15, 15, 25)  # supplier
        worksheet.set_column(16, 16, 10)  # qty
        worksheet.set_column(17, 17, 10)  # sat
        worksheet.set_column(18, 18, 15)  # harga
        worksheet.set_column(19, 19, 15)  # discount
        worksheet.set_column(20, 20, 15)  # dpp
        worksheet.set_column(21, 21, 15)  # ppn
        worksheet.set_column(22, 22, 15)  # total
        worksheet.set_column(23, 23, 15)  # total

        worksheet.merge_range('A1:C1', request.env.company.name, header)
        worksheet.merge_range('A2:C2', 'Laporan Invoice Detail', header)
        worksheet.merge_range('A3:C3', f'Periode : {start_str} s/d {end_str}', header)

        # Table header
        worksheet.write('A4', 'NO.FPB', tbl_header)
        worksheet.write('B4', 'TGL.FPB', tbl_header)
        worksheet.write('C4', 'KODE BARANG', tbl_header)
        worksheet.write('D4', 'NAMA BARANG', tbl_header)
        worksheet.write('E4', 'NO.PO', tbl_header)
        worksheet.write('F4', 'TGL.PO', tbl_header)
        worksheet.write('G4', 'NO.LPB', tbl_header)
        worksheet.write('H4', 'TGL.LPB', tbl_header)
        worksheet.write('I4', 'NO.INV', tbl_header)
        worksheet.write('J4', 'TGL.INV', tbl_header)
        worksheet.write('K4', 'NO.NPP', tbl_header)
        worksheet.write('L4', 'TGL.NPP', tbl_header)
        worksheet.write('M4', 'NO.PEMBAYARAN', tbl_header)
        worksheet.write('N4', 'TGL.PEMBAYARAN', tbl_header)
        worksheet.write('O4', 'DIV/CABANG', tbl_header)
        worksheet.write('P4', 'SUPPLIER', tbl_header)
        worksheet.write('Q4', 'QTY', tbl_header)
        worksheet.write('R4', 'SAT', tbl_header)
        worksheet.write('S4', 'HARGA', tbl_header)
        worksheet.write('T4', 'DISCOUNT', tbl_header)
        worksheet.write('U4', 'DPP', tbl_header)
        worksheet.write('V4', 'PPN', tbl_header)
        worksheet.write('W4', 'PPH', tbl_header)
        worksheet.write('X4', 'TOTAL PEMBELIAN', tbl_header)

        # Table body
        row = 4
        for data in am:
            for invoice_line in data.invoice_line_ids:
                ppn = 0
                pph = 0
                item = invoice_line.purchase_line_id
                if item:
                    for tax in invoice_line.tax_ids:
                        if (tax.tax_group_id.display_name == 'PPN'):
                            if (tax.price_include == False):
                                ppn += (tax.amount * invoice_line.price_subtotal)/100
                        elif (tax.tax_group_id.display_name == 'PPH'):
                            if (tax.price_include == False):
                                pph += (tax.amount * invoice_line.price_subtotal)/100
                    tax = invoice_line.price_total - invoice_line.price_subtotal+ invoice_line.discount
                    po = item.order_id
                    pick = po.picking_ids[0]
                    payment_name = ""
                    payment_date = None
                    payment_request_name = ""
                    payment_request_date = None

                    filter_prl = [('vendor_bill_id', '=', data.id)]

                    prl = http.request.env['payment.request.line'].sudo().search(filter_prl)
                    if len(prl) > 0:
                        payment_request_name = prl[0].payment_request_id.name
                        payment_request_date = prl[0].payment_request_id.date

                    filter_payment = [('ref', '=', data.name)]
                    payment = http.request.env['account.payment'].sudo().search(filter_payment)
                    if len(payment) > 0:
                        payment_name = payment[0].x_payment_proof_number
                        payment_date = payment[0].date

                    if data.amount_total == 0:
                        payment_date = data.invoice_date

                    worksheet.write(row, 0, po.x_fpb_id.no_fpb, tbl_body)
                    worksheet.write(row, 1, po.x_fpb_id.date_fpb, date_format)
                    worksheet.write(row, 2, invoice_line.product_id.barcode, tbl_body)
                    worksheet.write(row, 3, invoice_line.product_id.name, tbl_body)
                    worksheet.write(row, 4, po.name, tbl_body)
                    worksheet.write(row, 5, po.date_order, date_format)
                    worksheet.write(row, 6, pick.name, tbl_body)
                    worksheet.write(row, 7, pick.date, date_format)
                    worksheet.write(row, 8, invoice_line.move_name, tbl_body)
                    worksheet.write(row, 9, invoice_line.move_id.invoice_date, date_format)
                    worksheet.write(row, 10, payment_request_name, tbl_body)
                    worksheet.write(row, 11, payment_request_date, date_format)
                    worksheet.write(row, 12, payment_name, tbl_body)
                    worksheet.write(row, 13, payment_date, date_format)
                    worksheet.write(row, 14, str(po.x_fpb_id.department), tbl_body)
                    worksheet.write(row, 15, po.partner_id.name, tbl_body)
                    if invoice_line.product_id.name == 'Purchase Deposit':
                        worksheet.write(row, 16, "", tbl_body)
                        worksheet.write(row, 17, "", tbl_body)
                        worksheet.write(row, 18, "", tbl_body)
                        worksheet.write(row, 19, "", tbl_body)
                        worksheet.write(row, 20, "", tbl_body)
                        worksheet.write(row, 21, "", tbl_body)
                        worksheet.write(row, 22, "", tbl_body)
                        worksheet.write(row, 23, "", tbl_body)
                    else:
                        worksheet.write(row, 16, invoice_line.quantity,currency_format)
                        worksheet.write(row, 17, invoice_line.product_uom_id.name, tbl_body)
                        worksheet.write(row, 18, invoice_line.price_unit,currency_format)
                        worksheet.write(row, 19, invoice_line.discount, currency_format)
                        worksheet.write(row, 20, invoice_line.price_subtotal,currency_format)
                        worksheet.write(row, 21, ppn,currency_format)
                        worksheet.write(row, 22, pph,currency_format)
                        worksheet.write(row, 23, invoice_line.price_total,currency_format)

                    row += 1
        worksheet.write_formula(row, 16, f'=SUM(Q{5}:Q{row})', currency_format)
        worksheet.write_formula(row, 20, f'=SUM(U{5}:U{row})', currency_format)
        worksheet.write_formula(row, 21, f'=SUM(V{5}:V{row})', currency_format)
        worksheet.write_formula(row, 22, f'=SUM(W{5}:W{row})', currency_format)
        worksheet.write_formula(row, 23, f'=SUM(X{5}:X{row})', currency_format)
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
        del output
        gc.collect()

        return response
