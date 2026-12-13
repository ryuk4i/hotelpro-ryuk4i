from datetime import date

from odoo.tests import TransactionCase, tagged
from odoo.exceptions import AccessError


@tagged('post_install', '-at_install')
class TestSecurity(TransactionCase):

    def setUp(self):
        super().setUp()
        self.group_resepsionis = self.env.ref('hotel.group_resepsionis')
        self.group_manajer = self.env.ref('hotel.group_manajer')
        self.resepsionis = self.env['res.users'].create({
            'name': 'Resepsionis Uji',
            'login': 'resep_uji',
            'groups_id': [(6, 0, [self.group_resepsionis.id])],
        })
        self.manajer = self.env['res.users'].create({
            'name': 'Manajer Uji',
            'login': 'manajer_uji',
            'groups_id': [(6, 0, [self.group_manajer.id])],
        })
        self.room_type = self.env['hotel.room.type'].create({
            'name': 'Deluxe Uji',
            'code': 'TDLX',
            'capacity': 2,
            'base_rate': 500000,
        })
        self.rate_plan = self.env['hotel.rate.plan'].create({
            'name': 'Musim Akhir Pekan',
            'room_type_id': self.room_type.id,
            'date_start': date(2026, 1, 1),
            'date_end': date(2026, 12, 31),
            'weekday_rate': 500000,
            'weekend_rate': 600000,
        })

    # S12: Resepsionis tidak dapat mengubah rate plan (matriks Bagian 2)
    def test_s12_resepsionis_cannot_write_rate_plan(self):
        rate_plan = self.env['hotel.rate.plan'].with_user(self.resepsionis).browse(self.rate_plan.id)
        with self.assertRaises(AccessError):
            rate_plan.write({'weekday_rate': 700000})

    # S12b: Manajer dapat mengubah rate plan
    def test_s12b_manajer_can_write_rate_plan(self):
        rate_plan = self.env['hotel.rate.plan'].with_user(self.manajer).browse(self.rate_plan.id)
        rate_plan.write({'weekday_rate': 700000})
        self.assertEqual(rate_plan.weekday_rate, 700000)
