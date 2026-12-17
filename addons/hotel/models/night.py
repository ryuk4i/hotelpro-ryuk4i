from odoo import models, fields, api


class Night(models.Model):
    _name = 'hotel.night'
    _description = 'Malam'
    _order = 'date'

    reservation_id = fields.Many2one(
        'hotel.reservation', string='Reservasi', required=True, ondelete='cascade',
    )
    date = fields.Date(string='Tanggal', required=True)
    room_id = fields.Many2one(
        'hotel.room', string='Kamar', related='reservation_id.room_id', store=True,
    )
    rate_plan_id = fields.Many2one('hotel.rate.plan', string='Rate Plan')
    is_weekend = fields.Boolean(string='Akhir Pekan', compute='_compute_flags', store=True)
    is_saturday = fields.Boolean(string='Malam Sabtu', compute='_compute_flags', store=True)
    rate = fields.Monetary(string='Tarif', currency_field='currency_id')
    currency_id = fields.Many2one(
        'res.currency', string='Mata Uang', related='reservation_id.currency_id', store=True,
    )
    invoiced = fields.Boolean(string='Sudah Ditagih', default=False, copy=False)
    invoice_line_id = fields.Many2one(
        'account.move.line', string='Baris Invoice', readonly=True, copy=False,
    )

    @api.depends('date', 'rate_plan_id')
    def _compute_flags(self):
        for rec in self:
            rec.is_saturday = bool(rec.date) and rec.date.weekday() == 5
            if rec.rate_plan_id:
                rec.is_weekend = rec.rate_plan_id._is_weekend(rec.date)
            else:
                rec.is_weekend = bool(rec.date) and rec.date.weekday() in (4, 5)
