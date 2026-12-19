from datetime import date, timedelta

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError


@tagged('post_install', '-at_install')
class TestNightAudit(TransactionCase):
    """Night audit: berurutan, kunci folio, no-show, tolak belum check-out, KPI."""

    def setUp(self):
        super().setUp()
        self.room_type = self.env['hotel.room.type'].create({
            'name': 'NA', 'code': 'NA', 'capacity': 2, 'base_rate': 500000,
        })
        self.room1 = self.env['hotel.room'].create({'name': 'NA1', 'room_type_id': self.room_type.id})
        self.room2 = self.env['hotel.room'].create({'name': 'NA2', 'room_type_id': self.room_type.id})
        self.guest = self.env['res.partner'].create({'name': 'Tamu NA'})
        self.day = date(2020, 6, 1)  # tanggal lampau

    def _audit(self, d):
        return self.env['hotel.night.audit'].create({'audit_date': d})

    def _res(self, checkin, checkout, check_in=False):
        res = self.env['hotel.reservation'].create({
            'guest_id': self.guest.id, 'room_id': self.room1.id,
            'checkin_date': checkin, 'checkout_date': checkout, 'guest_count': 1,
        })
        res.confirm()
        if check_in:
            res.check_in()
        return res

    def test_sequential_required(self):
        self.env.company.hotel_audit_date = self.day
        with self.assertRaises(UserError):
            self._audit(self.day + timedelta(days=2)).action_close()

    def test_close_advances_and_locks_folio(self):
        self.env.company.hotel_audit_date = self.day - timedelta(days=1)
        self._audit(self.day).action_close()
        self.assertEqual(self.env.company.hotel_audit_date, self.day)
        res = self._res(self.day, self.day + timedelta(days=1))
        with self.assertRaises(UserError):
            self.env['hotel.folio.line'].create({
                'reservation_id': res.id, 'date': self.day, 'price_unit': 10000,
            })

    def test_no_show_on_close(self):
        self.env.company.hotel_audit_date = self.day - timedelta(days=1)
        res = self._res(self.day, self.day + timedelta(days=1))
        self.assertEqual(res.state, 'confirmed')
        self._audit(self.day).action_close()
        self.assertEqual(res.state, 'no_show')

    def test_reject_unclosed_checkout(self):
        self.env.company.hotel_audit_date = self.day - timedelta(days=1)
        self._res(self.day - timedelta(days=1), self.day, check_in=True)
        with self.assertRaises(UserError):
            self._audit(self.day).action_close()

    def test_kpi_matches_manual(self):
        # nonaktifkan kamar lain (mis. demo) agar kamar tersedia = 2 (NA1, NA2)
        (self.env['hotel.room'].search([]) - self.room1 - self.room2).write({'active': False})
        self._res(self.day, self.day + timedelta(days=1), check_in=True)
        stats = self._audit(self.day)._day_stats(self.day)
        self.assertEqual(stats['rooms_available'], 2)
        self.assertEqual(stats['rooms_occupied'], 1)
        self.assertAlmostEqual(stats['room_revenue'], 500000, 2)
        self.assertAlmostEqual(stats['occupancy'], 50.0, 2)   # 1/2
        self.assertAlmostEqual(stats['adr'], 500000, 2)        # 500000/1
        self.assertAlmostEqual(stats['revpar'], 250000, 2)     # 500000/2
