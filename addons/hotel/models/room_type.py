from odoo import models, fields, api
from odoo.exceptions import ValidationError


class RoomType(models.Model):
    _name = 'hotel.room.type'
    _description = 'Tipe Kamar'

    name = fields.Char(string='Nama', required=True)
    code = fields.Char(string='Kode', required=True)
    capacity = fields.Integer(string='Kapasitas', default=2)
    base_rate = fields.Monetary(
        string='Tarif Dasar',
        currency_field='currency_id',
        help='Tarif per malam bila tidak ada rate plan yang berlaku.',
    )
    is_nett = fields.Boolean(
        string='Harga Nett',
        help='Harga sudah termasuk Service Charge dan PBJT (varian A).',
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Mata Uang',
        default=lambda self: self.env.company.currency_id,
    )
    room_ids = fields.One2many('hotel.room', 'room_type_id', string='Kamar')
    rate_plan_ids = fields.One2many('hotel.rate.plan', 'room_type_id', string='Rate Plan')

    _sql_constraints = [
        ('code_uniq', 'unique(code)', 'Kode tipe kamar sudah dipakai.'),
        ('capacity_positive', 'CHECK(capacity > 0)', 'Kapasitas harus lebih dari 0.'),
    ]

    @api.constrains('capacity')
    def _check_capacity(self):
        for rec in self:
            if rec.capacity <= 0:
                raise ValidationError('Kapasitas harus lebih dari 0.')

    def _get_plan_for(self, date):
        """Rate plan yang berlaku untuk tipe kamar ini pada suatu tanggal."""
        self.ensure_one()
        return self.env['hotel.rate.plan'].search([
            ('room_type_id', '=', self.id),
            ('date_start', '<=', date),
            ('date_end', '>=', date),
        ], limit=1)

    def get_rate_for_date(self, date):
        """Tarif per malam pada tanggal tertentu (rate plan > tarif dasar)."""
        self.ensure_one()
        plan = self._get_plan_for(date)
        if plan:
            return plan.get_rate_for(date)
        return self.base_rate
