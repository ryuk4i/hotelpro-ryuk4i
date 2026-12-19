from datetime import date, datetime, time, timedelta

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestLateCheckout(TransactionCase):
    """Varian A: denda late check-out (50% s.d. 3 jam, 100% lebih dari 3 jam)."""

    def setUp(self):
        super().setUp()
        self.env.user.tz = 'UTC'  # agar perbandingan jam deterministik
        base = date(2030, 3, 4)
        while base.weekday() != 0:  # Senin, bukan malam Sabtu
            base += timedelta(days=1)
        self.monday = base
        self.room_type = self.env['hotel.room.type'].create({
            'name': 'LateOut', 'code': 'LO', 'capacity': 2, 'base_rate': 500000,
        })
        self.room = self.env['hotel.room'].create({'name': 'LO1', 'room_type_id': self.room_type.id})
        self.guest = self.env['res.partner'].create({'name': 'Tamu LO'})
        receivable = self.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        if receivable:
            self.guest.property_account_receivable_id = receivable

    def _checked_in(self):
        res = self.env['hotel.reservation'].create({
            'guest_id': self.guest.id, 'room_id': self.room.id,
            'checkin_date': self.monday, 'checkout_date': self.monday + timedelta(days=1),
            'guest_count': 1,
        })
        res.confirm()
        res.check_in()
        return res

    def _checkout_at(self, res, hour, minute=0):
        res.actual_checkout = datetime.combine(res.checkout_date, time(hour=hour, minute=minute))
        res.check_out()

    def _late_line(self, res):
        return res.folio_line_ids.filtered(lambda l: l.category == 'late_check_out')

    # Kasus batas: tepat 3 jam -> 50%
    def test_boundary_exactly_3h_is_50_percent(self):
        res = self._checked_in()          # malam terakhir Rp500.000
        self._checkout_at(res, 15)          # 12:00 -> 15:00 = tepat 3 jam
        line = self._late_line(res)
        self.assertEqual(len(line), 1)
        self.assertAlmostEqual(line.price_unit, 250000, 2)

    # Lebih dari 3 jam -> 100%
    def test_more_than_3h_is_100_percent(self):
        res = self._checked_in()
        self._checkout_at(res, 16)          # 4 jam
        self.assertAlmostEqual(self._late_line(res).price_unit, 500000, 2)

    # Tepat waktu -> tidak ada denda
    def test_on_time_no_fee(self):
        res = self._checked_in()
        self._checkout_at(res, 12)
        self.assertFalse(self._late_line(res))

    # Denda ikut pajak "++"
    def test_late_fee_has_taxes(self):
        res = self._checked_in()
        self._checkout_at(res, 15)
        line = self._late_line(res)
        self.assertTrue(line.tax_ids)
        self.assertAlmostEqual(line.amount_total, 250000 * 1.21, 1)

    # Jurnal invoice dari denda late check-out cocok dengan hitungan manual
    def test_late_fee_journal(self):
        res = self._checked_in()
        self._checkout_at(res, 15)  # 50% x 500.000 = 250.000 (DPP)
        res.action_create_invoice()
        move = res.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice')
        recv = move.line_ids.filtered(lambda l: l.account_id.account_type == 'asset_receivable')
        svc = move.line_ids.filtered(
            lambda l: l.account_id == self.env.ref('hotel.acc_hutang_service'))
        pbjt = move.line_ids.filtered(
            lambda l: l.account_id == self.env.ref('hotel.acc_hutang_pbjt'))
        # manual: DPP malam 500.000 + denda 250.000 = 750.000;
        # service 75.000; pbjt 82.500; total 907.500
        self.assertAlmostEqual(sum(recv.mapped('debit')), 907500, 1)
        self.assertAlmostEqual(sum(svc.mapped('credit')), 75000, 1)
        self.assertAlmostEqual(sum(pbjt.mapped('credit')), 82500, 1)
