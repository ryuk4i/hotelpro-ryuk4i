from datetime import date

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError


@tagged('post_install', '-at_install')
class TestReservation(TransactionCase):

    def setUp(self):
        super().setUp()
        # Deluxe Uji, kapasitas 2, tarif dasar 500rb
        self.room_type = self.env['hotel.room.type'].create({
            'name': 'Deluxe Uji',
            'code': 'TDLX',
            'capacity': 2,
            'base_rate': 500000,
        })
        self.room = self.env['hotel.room'].create({
            'name': 'T201',
            'room_type_id': self.room_type.id,
            'status': 'available',
            'clean_status': 'clean',
        })
        self.guest = self.env['res.partner'].create({'name': 'Tamu Uji'})
        # Rate plan musim akhir pekan: weekday 500rb, weekend 600rb
        self.rate_plan = self.env['hotel.rate.plan'].create({
            'name': 'Musim Akhir Pekan',
            'room_type_id': self.room_type.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'weekday_rate': 500000,
            'weekend_rate': 600000,
            'weekend_days': 'friday_saturday',
        })

    def _make_reservation(self, checkin, checkout, room=None, count=1):
        return self.env['hotel.reservation'].create({
            'guest_id': self.guest.id,
            'room_id': (room or self.room).id,
            'checkin_date': checkin,
            'checkout_date': checkout,
            'guest_count': count,
        })

    # S1: reservasi valid -> draft, lalu confirmed; baris malam dibuat per malam (R7)
    def test_s1_valid_reservation(self):
        reservation = self._make_reservation(date(2026, 12, 14), date(2026, 12, 16))  # Sen-Sel
        self.assertEqual(reservation.state, 'draft')
        reservation.confirm()
        self.assertEqual(reservation.state, 'confirmed')
        self.assertEqual(len(reservation.night_ids), 2)
        self.assertEqual(reservation.nights, 2)

    # S2: reservasi kedua beririsan pada kamar sama -> ditolak (R2)
    def test_s2_overlap_rejected(self):
        first = self._make_reservation(date(2026, 12, 14), date(2026, 12, 16))
        first.confirm()
        with self.assertRaises(ValidationError):
            self._make_reservation(date(2026, 12, 15), date(2026, 12, 17))

    # S3: checkout <= checkin -> ditolak (R1)
    def test_s3_bad_dates_rejected(self):
        with self.assertRaises(ValidationError):
            self._make_reservation(date(2026, 12, 15), date(2026, 12, 14))
        with self.assertRaises(ValidationError):
            self._make_reservation(date(2026, 12, 15), date(2026, 12, 15))

    # S4: jumlah tamu > kapasitas -> ditolak (R3)
    def test_s4_guest_count_rejected(self):
        with self.assertRaises(ValidationError):
            self._make_reservation(date(2026, 12, 14), date(2026, 12, 16), count=3)

    # S5: check-in dari draft ditolak; dari confirmed berhasil (R4)
    def test_s5_check_in_state(self):
        reservation = self._make_reservation(date(2026, 12, 14), date(2026, 12, 16))
        with self.assertRaises(Exception):
            reservation.check_in()  # masih draft
        reservation.confirm()
        reservation.check_in()
        self.assertEqual(reservation.state, 'checked_in')

    # S6: check-in -> kamar occupied; check-out -> kamar dirty (R9)
    def test_s6_room_status_transitions(self):
        reservation = self._make_reservation(date(2026, 12, 14), date(2026, 12, 16))
        reservation.confirm()
        reservation.check_in()
        self.assertEqual(self.room.status, 'occupied')
        reservation.check_out()
        self.assertEqual(self.room.status, 'dirty')
        self.assertEqual(self.room.clean_status, 'dirty')

    # S8 (Varian A): 1 malam yang mencakup malam Sabtu -> ditolak (R6)
    def test_s8_variant_saturday_1night_rejected(self):
        reservation = self._make_reservation(date(2026, 12, 12), date(2026, 12, 13))  # Sabtu 1 malam
        with self.assertRaises(ValidationError):
            reservation.confirm()
        self.assertEqual(reservation.state, 'draft')

    # S9 (Varian A): 2 malam yang mencakup malam Sabtu -> diterima (R6)
    def test_s9_variant_saturday_2nights_accepted(self):
        reservation = self._make_reservation(date(2026, 12, 11), date(2026, 12, 13))  # Jumat-Sabtu, 2 malam
        reservation.confirm()
        self.assertEqual(reservation.state, 'confirmed')
        self.assertEqual(len(reservation.night_ids), 2)

    # S10: tarif per malam mengikuti rate plan; total contoh 4 = 1.700.000 (R7)
    def test_s10_rate_calculation(self):
        reservation = self._make_reservation(date(2026, 12, 10), date(2026, 12, 13))  # Kam-Jum-Sab
        reservation.confirm()
        rates = sorted(reservation.night_ids.mapped('rate'))
        self.assertEqual(rates, [500000, 600000, 600000])
        self.assertEqual(reservation.room_total, 1700000)
