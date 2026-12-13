from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.tools.translate import _


class RatePlan(models.Model):
    _name = 'hotel.rate.plan'
    _description = 'Rate Plan'

    name = fields.Char(string='Nama', required=True)
    room_type_id = fields.Many2one('hotel.room.type', string='Tipe Kamar', required=True)
    date_start = fields.Date(string='Mulai Berlaku', required=True)
    date_end = fields.Date(string='Akhir Berlaku', required=True)
    weekday_rate = fields.Monetary(string='Tarif Hari Kerja', currency_field='currency_id')
    weekend_rate = fields.Monetary(string='Tarif Akhir Pekan', currency_field='currency_id')
    currency_id = fields.Many2one(
        'res.currency',
        string='Mata Uang',
        default=lambda self: self.env.company.currency_id,
    )
    weekend_days = fields.Selection([
        ('friday_saturday', 'Jumat & Sabtu'),
        ('saturday_sunday', 'Sabtu & Minggu'),
        ('saturday', 'Sabtu saja'),
    ], string='Hari Akhir Pekan', default='friday_saturday', required=True)

    _sql_constraints = [
        ('rate_positive', 'CHECK(weekday_rate >= 0 AND weekend_rate >= 0)', 'Tarif tidak boleh negatif.'),
    ]

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for rec in self:
            if rec.date_end < rec.date_start:
                raise ValidationError(_('Tanggal akhir berlaku tidak boleh sebelum tanggal mulai.'))

    @api.constrains('room_type_id', 'date_start', 'date_end')
    def _check_no_overlap(self):
        """R8: hanya satu rate plan boleh berlaku per tipe kamar per tanggal."""
        for rec in self:
            overlapping = self.search([
                ('room_type_id', '=', rec.room_type_id.id),
                ('date_start', '<=', rec.date_end),
                ('date_end', '>=', rec.date_start),
                ('id', '!=', rec.id),
            ])
            if overlapping:
                raise ValidationError(
                    _('Sudah ada rate plan lain (%s) yang berlaku pada rentang tanggal tersebut untuk tipe kamar ini.')
                    % overlapping[0].name
                )

    def _is_weekend(self, date):
        """Apakah suatu tanggal termasuk malam akhir pekan sesuai pengaturan."""
        self.ensure_one()
        dow = date.weekday()  # Senin=0 ... Minggu=6
        if self.weekend_days == 'saturday':
            return dow == 5
        if self.weekend_days == 'saturday_sunday':
            return dow in (5, 6)
        return dow in (4, 5)  # friday_saturday (default)

    def get_rate_for(self, date):
        """Tarif malam tersebut menurut rate plan ini."""
        self.ensure_one()
        return self.weekend_rate if self._is_weekend(date) else self.weekday_rate
