from datetime import date

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError


@tagged('post_install', '-at_install')
class TestStock(TransactionCase):
    """Anti double booking: stok per tipe kamar, kamar fisik, status stok, ubah reservasi, varian A."""

    def setUp(self):
        super().setUp()
        self.guest = self.env['res.partner'].create({'name': 'Tamu Stok'})
        # Tipe dengan 2 kamar fisik (untuk uji stok & kamar perawatan)
        self.type = self.env['hotel.room.type'].create({
            'name': 'Deluxe Stok', 'code': 'DSTK', 'capacity': 2, 'base_rate': 500000,
        })
        self.room1 = self.env['hotel.room'].create({'name': 'U1', 'room_type_id': self.type.id})
        self.room2 = self.env['hotel.room'].create({'name': 'U2', 'room_type_id': self.type.id})

    def _book(self, checkin, checkout, room=None, confirm=True):
        res = self.env['hotel.reservation'].create({
            'guest_id': self.guest.id,
            'room_id': (room or self.room1).id,
            'checkin_date': checkin,
            'checkout_date': checkout,
            'guest_count': 1,
        })
        if confirm:
            res.confirm()
        return res

    # --- Partisi tanggal terhadap reservasi A (10-12 Mar 2030, confirmed) ---

    def _book_a(self):
        return self._book(date(2030, 3, 10), date(2030, 3, 12))

    def test_p1_before_allowed(self):
        self._book_a()
        b = self._book(date(2030, 3, 7), date(2030, 3, 9))
        self.assertEqual(b.state, 'confirmed')

    def test_p2_touch_front_allowed(self):
        self._book_a()
        b = self._book(date(2030, 3, 8), date(2030, 3, 10))  # check-out 10 = check-in A
        self.assertEqual(b.state, 'confirmed')

    def test_p3_overlap_front_rejected(self):
        self._book_a()
        with self.assertRaises(ValidationError):
            self._book(date(2030, 3, 9), date(2030, 3, 11), confirm=False)

    def test_p4_same_range_rejected(self):
        self._book_a()
        with self.assertRaises(ValidationError):
            self._book(date(2030, 3, 10), date(2030, 3, 12), confirm=False)

    def test_p5_inside_rejected(self):
        self._book_a()
        with self.assertRaises(ValidationError):
            self._book(date(2030, 3, 10), date(2030, 3, 11), confirm=False)

    def test_p6_overlap_back_rejected(self):
        self._book_a()
        with self.assertRaises(ValidationError):
            self._book(date(2030, 3, 11), date(2030, 3, 13), confirm=False)

    def test_p7_touch_back_allowed(self):
        self._book_a()
        b = self._book(date(2030, 3, 12), date(2030, 3, 14))  # check-in 12 = check-out A
        self.assertEqual(b.state, 'confirmed')

    def test_p8_after_allowed(self):
        self._book_a()
        b = self._book(date(2030, 3, 13), date(2030, 3, 15))
        self.assertEqual(b.state, 'confirmed')

    # --- Status yang tidak memegang stok ---

    def test_draft_does_not_hold_stock(self):
        # Reservasi draft tidak memegang stok: reservasi lain di kamar sama boleh dikonfirmasi.
        a = self._book(date(2030, 3, 10), date(2030, 3, 12), confirm=False)
        b = self._book(date(2030, 3, 10), date(2030, 3, 12))
        self.assertEqual(b.state, 'confirmed')
        # Saat draft tadi dikonfirmasi, baru terdeteksi bentrok dengan b.
        with self.assertRaises(ValidationError):
            a.confirm()

    def test_cancelled_does_not_hold_stock(self):
        a = self._book(date(2030, 3, 10), date(2030, 3, 12))
        a.cancel()
        b = self._book(date(2030, 3, 10), date(2030, 3, 12))
        self.assertEqual(b.state, 'confirmed')

    def test_no_show_does_not_hold_stock(self):
        a = self._book(date(2030, 3, 10), date(2030, 3, 12))
        a.mark_no_show()
        self.assertEqual(a.state, 'no_show')
        b = self._book(date(2030, 3, 10), date(2030, 3, 12))
        self.assertEqual(b.state, 'confirmed')

    # --- Kamar perawatan tidak dihitung sebagai stok ---

    def test_maintenance_room_not_counted(self):
        self.room2.status = 'maintenance'  # tipe jadi hanya 1 kamar yang bisa dijual
        self._book(date(2030, 3, 10), date(2030, 3, 12), room=self.room1)  # held 1 = sellable 1
        other_type = self.env['hotel.room.type'].create({
            'name': 'Suite Stok', 'code': 'SSTK', 'capacity': 2, 'base_rate': 800000,
        })
        suite = self.env['hotel.room'].create({'name': 'S1', 'room_type_id': other_type.id})
        a = self._book(date(2030, 3, 10), date(2030, 3, 12), room=suite)
        # Pindah ke kamar perawatan pada tipe yang sudah penuh -> stok terlampaui.
        with self.assertRaises(ValidationError):
            a.write({'room_id': self.room2.id})

    # --- Ubah reservasi (bukan hanya buat baru) ---

    def test_extend_causes_conflict(self):
        a = self._book(date(2030, 3, 10), date(2030, 3, 12))
        self._book(date(2030, 3, 13), date(2030, 3, 15))  # menempel di belakang
        with self.assertRaises(ValidationError):
            a.write({'checkout_date': date(2030, 3, 14)})  # kini beririsan

    # --- Varian A (LIK-01): malam Sabtu wajib minimal 2 malam ---

    def test_variant_saturday_single_night_rejected(self):
        # 12 Des 2026 adalah hari Sabtu -> 1 malam yang mencakup malam Sabtu ditolak.
        with self.assertRaises(ValidationError):
            self._book(date(2026, 12, 12), date(2026, 12, 13))
