from datetime import date, timedelta

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPayment(TransactionCase):
    """DP, rekonsiliasi ke invoice, dan tagihan korporat."""

    def setUp(self):
        super().setUp()
        base = date(2030, 3, 4)
        while base.weekday() != 0:
            base += timedelta(days=1)
        self.monday = base
        if not self.env['account.journal'].search([('type', '=', 'bank')], limit=1):
            self.env['account.journal'].create({'name': 'Bank Uji', 'type': 'bank', 'code': 'BNKU'})
        self.receivable = self.env['account.account'].search(
            [('account_type', '=', 'asset_receivable')], limit=1)
        self.room_type = self.env['hotel.room.type'].create({
            'name': 'Pay', 'code': 'PAY', 'capacity': 2, 'base_rate': 0,
        })
        self.room = self.env['hotel.room'].create({'name': 'PAY1', 'room_type_id': self.room_type.id})
        self.guest = self._partner('Tamu Pay')

    def _partner(self, name, company=False):
        p = self.env['res.partner'].create({'name': name, 'is_company': company})
        if self.receivable:
            p.property_account_receivable_id = self.receivable
        return p

    def _confirmed(self, rates):
        res = self.env['hotel.reservation'].create({
            'guest_id': self.guest.id, 'room_id': self.room.id,
            'checkin_date': self.monday,
            'checkout_date': self.monday + timedelta(days=len(rates)),
            'guest_count': 1,
        })
        res.confirm()
        for night, rate in zip(res.night_ids.sorted('date'), rates):
            night.rate = rate
        return res

    def test_dp_required_rounding(self):
        res = self._confirmed([1000000])
        self.assertAlmostEqual(res.total_tagihan, 1210000, 2)
        # ceil(1.210.000 x 30% / 1000) x 1000 = 363.000
        self.assertAlmostEqual(res.dp_required, 363000, 2)

    def test_dp_reconciled_with_invoice(self):
        res = self._confirmed([1000000])
        res.action_create_invoice()
        inv = res.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice')
        inv.invalidate_recordset()
        self.assertAlmostEqual(inv.amount_residual, 1210000, 2)

        res.action_register_dp(363000)
        self.env.flush_all()
        inv.invalidate_recordset()
        res.invalidate_recordset()
        self.assertAlmostEqual(inv.amount_residual, 847000, 2)
        self.assertAlmostEqual(res.amount_due, 847000, 2)
        self.assertEqual(res.payment_state, 'partial')

    def test_corporate_invoice_partner(self):
        corp = self._partner('PT Maju Jaya', company=True)
        res = self._confirmed([1000000])
        res.corporate_id = corp
        res.action_create_invoice()
        inv = res.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice')
        self.assertEqual(inv.partner_id, corp)
