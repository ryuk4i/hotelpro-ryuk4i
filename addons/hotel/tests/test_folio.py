from datetime import date, timedelta

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError, ValidationError


@tagged('post_install', '-at_install')
class TestFolio(TransactionCase):

    def setUp(self):
        super().setUp()
        # Senin pasti, agar tidak menyentuh aturan malam Sabtu
        base = date(2030, 3, 4)
        while base.weekday() != 0:
            base += timedelta(days=1)
        self.monday = base

        self.service = self.env.ref('hotel.tax_service_charge')
        self.pbjt = self.env.ref('hotel.tax_pbjt')
        self.taxes = self.service | self.pbjt

        self.guest = self.env['res.partner'].create({'name': 'Tamu Folio'})
        receivable = self.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        if receivable:
            self.guest.property_account_receivable_id = receivable

        self.room_type = self.env['hotel.room.type'].create({
            'name': 'Deluxe Folio', 'code': 'DFOL', 'capacity': 2, 'base_rate': 0,
        })
        self.room = self.env['hotel.room'].create({
            'name': 'F1', 'room_type_id': self.room_type.id,
        })
        self.room_type_nett = self.env['hotel.room.type'].create({
            'name': 'Nett Folio', 'code': 'NFOL', 'capacity': 2, 'base_rate': 0,
            'is_nett': True,
        })
        self.room_nett = self.env['hotel.room'].create({
            'name': 'F2', 'room_type_id': self.room_type_nett.id,
        })

    def _confirmed(self, night_rates, room=None):
        room = room or self.room
        checkin = self.monday
        checkout = self.monday + timedelta(days=len(night_rates))
        res = self.env['hotel.reservation'].create({
            'guest_id': self.guest.id,
            'room_id': room.id,
            'checkin_date': checkin,
            'checkout_date': checkout,
            'guest_count': 1,
        })
        res.confirm()
        for night, rate in zip(res.night_ids.sorted('date'), night_rates):
            night.rate = rate
        return res

    def _folio(self, res, price, qty=1):
        return self.env['hotel.folio.line'].create({
            'reservation_id': res.id,
            'price_unit': price,
            'qty': qty,
            'tax_ids': [(6, 0, self.taxes.ids)],
        })

    # --- Ringkasan pajak "++" ---
    def test_summary_plus_plus(self):
        res = self._confirmed([600000, 720000])
        self._folio(res, 100000)
        self.assertAlmostEqual(res.subtotal_dpp, 1420000, 2)
        self.assertAlmostEqual(res.service_charge, 142000, 2)
        self.assertAlmostEqual(res.pbjt, 156200, 2)
        self.assertAlmostEqual(res.total_tagihan, 1718200, 2)

    # --- Varian A: harga nett ---
    def test_summary_nett(self):
        res = self._confirmed([605000, 605000], room=self.room_nett)
        self.assertAlmostEqual(res.subtotal_dpp, 1000000, 2)
        self.assertAlmostEqual(res.service_charge, 100000, 2)
        self.assertAlmostEqual(res.pbjt, 110000, 2)
        self.assertAlmostEqual(res.total_tagihan, 1210000, 2)

    # --- Invoice: jurnal seimbang & akun benar ---
    def test_invoice_journal(self):
        res = self._confirmed([500000])
        self._folio(res, 50000)
        res.action_create_invoice()
        move = self.env['account.move'].search([('invoice_origin', '=', res.name)], limit=1)
        self.assertEqual(move.state, 'posted')
        debit = sum(move.line_ids.mapped('debit'))
        credit = sum(move.line_ids.mapped('credit'))
        self.assertAlmostEqual(debit, credit, 2)
        receivable = move.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
        self.assertAlmostEqual(receivable.debit, move.amount_total, 2)
        service_line = move.line_ids.filtered(
            lambda l: l.account_id == self.env.ref('hotel.acc_hutang_service'))
        pbjt_line = move.line_ids.filtered(
            lambda l: l.account_id == self.env.ref('hotel.acc_hutang_pbjt'))
        self.assertAlmostEqual(sum(service_line.mapped('credit')), 55000, 2)
        self.assertAlmostEqual(sum(pbjt_line.mapped('credit')), 60500, 2)

    # --- Invoice kedua hanya berisi charge baru ---
    def test_second_invoice_only_new_charge(self):
        res = self._confirmed([500000])
        self._folio(res, 50000)
        res.action_create_invoice()
        first = self.env['account.move'].search([('invoice_origin', '=', res.name)])
        self._folio(res, 25000)
        res.action_create_invoice()
        second = self.env['account.move'].search([('invoice_origin', '=', res.name)]) - first
        self.assertEqual(len(second), 1)
        self.assertEqual(len(second.invoice_line_ids), 1)
        self.assertAlmostEqual(second.invoice_line_ids.price_unit, 25000, 2)

    # --- Invoice ditolak untuk status draft ---
    def test_invoice_rejected_for_draft(self):
        res = self.env['hotel.reservation'].create({
            'guest_id': self.guest.id, 'room_id': self.room.id,
            'checkin_date': self.monday,
            'checkout_date': self.monday + timedelta(days=1),
            'guest_count': 1,
        })
        with self.assertRaises(UserError):
            res.action_create_invoice()
