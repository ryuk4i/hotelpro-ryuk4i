from datetime import timedelta

from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _


class Reservation(models.Model):
    _name = 'hotel.reservation'
    _description = 'Reservasi'

    name = fields.Char(
        string='Nomor Reservasi',
        default=lambda self: self.env['ir.sequence'].next_by_code('hotel.reservation') or _('Baru'),
    )
    guest_id = fields.Many2one('res.partner', string='Tamu', required=True)
    room_id = fields.Many2one('hotel.room', string='Kamar', required=True)
    checkin_date = fields.Date(string='Check-in', required=True)
    checkout_date = fields.Date(string='Check-out', required=True)
    nights = fields.Integer(string='Jumlah Malam', compute='_compute_nights', store=True)
    guest_count = fields.Integer(string='Jumlah Tamu', default=1, required=True)
    rate_plan_id = fields.Many2one(
        'hotel.rate.plan', string='Rate Plan', compute='_compute_rate_plan', store=True,
    )
    night_ids = fields.One2many('hotel.night', 'reservation_id', string='Malam')
    room_total = fields.Monetary(
        string='Total Kamar', compute='_compute_room_total', store=True, currency_field='currency_id',
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Mata Uang',
        default=lambda self: self.env.company.currency_id,
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Terkonfirmasi'),
        ('checked_in', 'Check-in'),
        ('checked_out', 'Check-out'),
        ('no_show', 'Tidak Datang'),
        ('cancelled', 'Dibatalkan'),
    ], string='Status', default='draft', required=True)

    # Status yang memegang stok kamar. Draft (pending) dan Dibatalkan/Tidak Datang tidak.
    STATE_HOLDS_STOCK = ('confirmed', 'checked_in', 'checked_out')

    @api.depends('checkin_date', 'checkout_date')
    def _compute_nights(self):
        for rec in self:
            if rec.checkin_date and rec.checkout_date:
                rec.nights = (rec.checkout_date - rec.checkin_date).days
            else:
                rec.nights = 0

    @api.depends('night_ids.rate_plan_id', 'checkin_date', 'room_id')
    def _compute_rate_plan(self):
        for rec in self:
            if rec.night_ids:
                rec.rate_plan_id = rec.night_ids[0].rate_plan_id
            elif rec.room_id and rec.checkin_date:
                plan = rec.room_id.room_type_id._get_plan_for(rec.checkin_date)
                rec.rate_plan_id = plan.id if plan else False
            else:
                rec.rate_plan_id = False

    @api.depends('night_ids.rate')
    def _compute_room_total(self):
        for rec in self:
            rec.room_total = sum(rec.night_ids.mapped('rate'))

    @api.constrains('checkin_date', 'checkout_date')
    def _check_dates(self):
        """R1: checkout harus setelah checkin (minimal 1 malam)."""
        for rec in self:
            if rec.checkin_date and rec.checkout_date and rec.checkout_date <= rec.checkin_date:
                raise ValidationError(_('Tanggal check-out harus setelah tanggal check-in.'))

    @api.constrains('room_id', 'checkin_date', 'checkout_date')
    def _check_no_overlap(self):
        """R2: satu kamar fisik tidak boleh dipakai dua reservasi pemegang stok pada malam yang sama."""
        for rec in self:
            if not (rec.room_id and rec.checkin_date and rec.checkout_date):
                continue
            domain = [
                ('room_id', '=', rec.room_id.id),
                ('checkin_date', '<', rec.checkout_date),
                ('checkout_date', '>', rec.checkin_date),
                ('state', 'in', list(rec.STATE_HOLDS_STOCK)),
            ]
            if rec.id:
                domain.append(('id', '!=', rec.id))
            if self.search(domain):
                raise ValidationError(_('Kamar %s sudah dipakai reservasi lain pada rentang tanggal tersebut.') % rec.room_id.name)

    @api.constrains('guest_count', 'room_id')
    def _check_guest_count(self):
        """R3: jumlah tamu tidak boleh melebihi kapasitas tipe kamar."""
        for rec in self:
            if rec.room_id and rec.guest_count > rec.room_id.room_type_id.capacity:
                raise ValidationError(
                    _('Jumlah tamu (%s) melebihi kapasitas tipe kamar %s (%s orang).')
                    % (rec.guest_count, rec.room_id.room_type_id.name, rec.room_id.room_type_id.capacity)
                )

    # --- Anti double booking: stok per tipe kamar per malam ---

    def _sellable_room_count(self, room_type):
        """Jumlah kamar yang bisa dijual: aktif dan tidak berstatus perawatan/diblokir."""
        return self.env['hotel.room'].search_count([
            ('room_type_id', '=', room_type.id),
            ('active', '=', True),
            ('status', '!=', 'maintenance'),
        ])

    def _held_count(self, room_type, date):
        """Jumlah reservasi pemegang stok pada satu malam untuk tipe kamar ini (selain reservasi ini)."""
        domain = [
            ('room_id.room_type_id', '=', room_type.id),
            ('state', 'in', list(self.STATE_HOLDS_STOCK)),
            ('checkin_date', '<=', date),
            ('checkout_date', '>', date),
        ]
        if self.id:
            domain.append(('id', '!=', self.id))
        return self.env['hotel.reservation'].search_count(domain)

    def _assert_stock_available(self, room_type, checkin, checkout):
        """Kunci baris tipe kamar (FOR UPDATE) lalu pastikan stok cukup untuk setiap malam.

        Penguncian mencegah race condition: dua permintaan bersamaan untuk kamar terakhir
        akan diproses berurutan, sehingga yang kedua melihat sisa stok sudah berkurang.
        """
        self.ensure_one()
        self.env.cr.execute(
            'SELECT id FROM hotel_room_type WHERE id = %s FOR UPDATE', [room_type.id])
        date = checkin
        while date < checkout:
            sellable = self._sellable_room_count(room_type)
            held = self._held_count(room_type, date)
            if held + 1 > sellable:
                raise ValidationError(_(
                    'Tipe kamar %(type)s penuh pada %(date)s: %(sellable)s kamar tersedia, '
                    '%(held)s sudah dipesan.'
                ) % {
                    'type': room_type.name,
                    'date': date.strftime('%d-%m-%Y'),
                    'sellable': sellable,
                    'held': held,
                })
            date += timedelta(days=1)

    @api.constrains('room_id', 'checkin_date', 'checkout_date')
    def _check_room_stock(self):
        """R10: stok per tipe kamar per malam tidak boleh terlampaui saat reservasi memegang stok."""
        for rec in self:
            if (rec.state in rec.STATE_HOLDS_STOCK and rec.room_id
                    and rec.checkin_date and rec.checkout_date):
                rec._assert_stock_available(
                    rec.room_id.room_type_id, rec.checkin_date, rec.checkout_date)

    def _has_saturday_night(self):
        """Apakah rentang menginap mencakup malam Sabtu (tanggal hari Sabtu)."""
        self.ensure_one()
        if not (self.checkin_date and self.checkout_date):
            return False
        date = self.checkin_date
        while date < self.checkout_date:
            if date.weekday() == 5:  # Sabtu
                return True
            date += timedelta(days=1)
        return False

    def _check_weekend_min_2_nights(self):
        """R6 (Varian A): reservasi yang mencakup malam Sabtu wajib minimal 2 malam."""
        for rec in self:
            if rec._has_saturday_night() and rec.nights < 2:
                raise ValidationError(_('Reservasi yang mencakup malam Sabtu wajib minimal 2 malam.'))

    def _build_nights(self):
        """R7: buat satu baris malam per malam menginap dengan tarif dari rate plan."""
        Night = self.env['hotel.night']
        for rec in self:
            rec.night_ids.unlink()
            date = rec.checkin_date
            while date < rec.checkout_date:
                room_type = rec.room_id.room_type_id
                plan = room_type._get_plan_for(date)
                rate = plan.get_rate_for(date) if plan else room_type.base_rate
                Night.create({
                    'reservation_id': rec.id,
                    'date': date,
                    'rate_plan_id': plan.id if plan else False,
                    'rate': rate,
                })
                date += timedelta(days=1)

    def confirm(self):
        """draft -> confirmed; validasi aturan dan bangun baris malam."""
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Hanya reservasi draft yang dapat dikonfirmasi.'))
            rec._check_weekend_min_2_nights()
            rec._check_no_overlap()
            rec._assert_stock_available(
                rec.room_id.room_type_id, rec.checkin_date, rec.checkout_date)
            rec._build_nights()
            rec.write({'state': 'confirmed'})
        return True

    def check_in(self):
        """confirmed -> checked_in; kamar menjadi occupied."""
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_('Hanya reservasi terkonfirmasi yang dapat di-check-in.'))
            if rec.room_id.status in ('dirty', 'maintenance'):
                raise UserError(_('Kamar %s tidak dapat di-check-in karena statusnya "%s".') % (rec.room_id.name, rec.room_id.status))
            rec.room_id.write({'status': 'occupied'})
            rec.write({'state': 'checked_in'})
        return True

    def check_out(self):
        """checked_in -> checked_out; kamar menjadi kotor (dirty)."""
        for rec in self:
            if rec.state != 'checked_in':
                raise UserError(_('Hanya reservasi yang sudah check-in yang dapat di-check-out.'))
            rec.room_id.write({'status': 'dirty', 'clean_status': 'dirty'})
            rec.write({'state': 'checked_out'})
        return True

    def cancel(self):
        """Pembatalan; tidak boleh setelah check-out."""
        for rec in self:
            if rec.state == 'checked_out':
                raise UserError(_('Reservasi yang sudah check-out tidak dapat dibatalkan.'))
            rec.write({'state': 'cancelled'})
        return True

    def mark_no_show(self):
        """Tamu tidak datang; reservasi terkonfirmasi dilepas stoknya."""
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_('Hanya reservasi terkonfirmasi yang dapat ditandai tidak datang.'))
            rec.write({'state': 'no_show'})
        return True
