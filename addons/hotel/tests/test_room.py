from datetime import date

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import UserError


@tagged('post_install', '-at_install')
class TestRoom(TransactionCase):

    def setUp(self):
        super().setUp()
        self.room_type = self.env['hotel.room.type'].create({
            'name': 'Deluxe Uji',
            'code': 'TDLX',
            'capacity': 2,
            'base_rate': 500000,
        })
        self.room = self.env['hotel.room'].create({
            'name': 'T201',
            'room_type_id': self.room_type.id,
        })
        self.guest = self.env['res.partner'].create({'name': 'Tamu Uji'})

    # S7: housekeeping mark_clean -> kamar kembali available (B7)
    def test_s7_mark_clean(self):
        self.room.write({'status': 'dirty', 'clean_status': 'dirty'})
        self.room.mark_clean()
        self.assertEqual(self.room.status, 'available')
        self.assertEqual(self.room.clean_status, 'clean')

    # S11: hapus kamar yang masih punya reservasi -> ditolak (B8)
    def test_s11_delete_room_with_reservation(self):
        self.env['hotel.reservation'].create({
            'guest_id': self.guest.id,
            'room_id': self.room.id,
            'checkin_date': date(2026, 12, 14),
            'checkout_date': date(2026, 12, 16),
            'guest_count': 1,
        })
        with self.assertRaises(UserError):
            self.room.unlink()
