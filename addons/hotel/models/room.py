from odoo import models, fields
from odoo.exceptions import UserError
from odoo.tools.translate import _


class Room(models.Model):
    _name = 'hotel.room'
    _description = 'Kamar'

    name = fields.Char(string='Nomor Kamar', required=True)
    room_type_id = fields.Many2one('hotel.room.type', string='Tipe Kamar', required=True)
    floor = fields.Integer(string='Lantai')
    status = fields.Selection([
        ('available', 'Tersedia'),
        ('occupied', 'Terpakai'),
        ('dirty', 'Kotor'),
        ('maintenance', 'Perawatan'),
    ], string='Status', default='available', required=True)
    clean_status = fields.Selection([
        ('clean', 'Bersih'),
        ('dirty', 'Kotor'),
    ], string='Status Kebersihan', default='clean', required=True)
    active = fields.Boolean(string='Aktif', default=True)

    _sql_constraints = [
        ('name_uniq', 'unique(name)', 'Nomor kamar sudah dipakai.'),
    ]

    def mark_clean(self):
        """Housekeeping membersihkan kamar; kamar kembali tersedia."""
        for rec in self:
            rec.write({'clean_status': 'clean', 'status': 'available'})
        return True

    def unlink(self):
        """B8: Kamar tidak boleh dihapus bila masih memiliki reservasi."""
        for rec in self:
            reservation_count = self.env['hotel.reservation'].search_count([
                ('room_id', '=', rec.id),
            ])
            if reservation_count:
                raise UserError(_('Kamar %s tidak dapat dihapus karena masih memiliki reservasi.') % rec.name)
        return super().unlink()
