from datetime import timedelta

from odoo import models, fields
from odoo.exceptions import UserError
from odoo.tools.translate import _


class NightAudit(models.Model):
    _name = 'hotel.night.audit'
    _description = 'Night Audit'
    _order = 'audit_date desc'

    audit_date = fields.Date(string='Tanggal Audit', required=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('closed', 'Ditutup')], string='Status', default='draft')
    rooms_available = fields.Integer(string='Kamar Tersedia', readonly=True)
    rooms_occupied = fields.Integer(string='Kamar Terisi', readonly=True)
    room_revenue = fields.Monetary(
        string='Pendapatan Kamar', currency_field='currency_id', readonly=True)
    occupancy = fields.Float(string='Okupansi (%)', readonly=True)
    adr = fields.Monetary(string='ADR', currency_field='currency_id', readonly=True)
    revpar = fields.Monetary(string='RevPAR', currency_field='currency_id', readonly=True)
    currency_id = fields.Many2one(
        'res.currency', default=lambda self: self.env.company.currency_id)

    def _day_stats(self, day):
        """Hitung kamar tersedia, terisi, pendapatan, okupansi, ADR, RevPAR untuk satu hari."""
        Room = self.env['hotel.room']
        available = Room.search_count([('active', '=', True), ('status', '!=', 'maintenance')])
        nights = self.env['hotel.night'].search([
            ('date', '=', day),
            ('reservation_id.state', 'in', ('checked_in', 'checked_out')),
        ])
        occupied = len(nights)
        revenue = sum(nights.mapped('rate'))
        return {
            'rooms_available': available,
            'rooms_occupied': occupied,
            'room_revenue': revenue,
            'occupancy': (occupied / available * 100.0) if available else 0.0,
            'adr': (revenue / occupied) if occupied else 0.0,
            'revpar': (revenue / available) if available else 0.0,
        }

    def action_close(self):
        """Tutup hari bisnis: berurutan, tolak tamu belum check-out, no-show otomatis, simpan statistik, kunci folio."""
        for rec in self:
            if rec.state == 'closed':
                raise UserError(_('Audit tanggal %s sudah ditutup.') % rec.audit_date)
            today = fields.Date.context_today(self)
            if rec.audit_date > today:
                raise UserError(_('Tidak boleh menutup tanggal yang belum terjadi.'))
            company = self.env.company
            last = company.hotel_audit_date
            if last and rec.audit_date != last + timedelta(days=1):
                raise UserError(_('Hari bisnis harus berurutan: yang boleh ditutup hanya %s.')
                                % (last + timedelta(days=1)))
            pending = self.env['hotel.reservation'].search([
                ('state', '=', 'checked_in'), ('checkout_date', '<=', rec.audit_date)])
            if pending:
                raise UserError(_('Masih ada tamu yang belum check-out: %s.')
                                % ', '.join(pending.mapped('name')))
            # Calon no-show -> No-show (stok dilepas)
            no_shows = self.env['hotel.reservation'].search([
                ('state', '=', 'confirmed'), ('checkin_date', '<=', rec.audit_date)])
            no_shows.write({'state': 'no_show'})
            stats = rec._day_stats(rec.audit_date)
            rec.write(dict(stats, state='closed'))
            company.hotel_audit_date = rec.audit_date
        return True
