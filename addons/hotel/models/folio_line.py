from odoo import models, fields, api
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _


class FolioLine(models.Model):
    _name = 'hotel.folio.line'
    _description = 'Baris Folio'
    _order = 'date, id'

    reservation_id = fields.Many2one(
        'hotel.reservation', string='Reservasi', required=True, ondelete='cascade')
    date = fields.Date(string='Tanggal', required=True, default=fields.Date.context_today)
    category = fields.Selection([
        ('laundry', 'Laundry'),
        ('minibar', 'Minibar'),
        ('restoran', 'Restoran'),
        ('early_check_in', 'Early Check-in'),
        ('late_check_out', 'Late Check-out'),
        ('kerusakan', 'Kerusakan'),
        ('lain', 'Lain-lain'),
    ], string='Kategori', default='lain', required=True)
    product_id = fields.Many2one('product.product', string='Produk')
    description = fields.Char(string='Keterangan')
    qty = fields.Float(string='Qty', default=1.0)
    price_unit = fields.Monetary(string='Harga Satuan', currency_field='currency_id')
    currency_id = fields.Many2one(
        'res.currency', string='Mata Uang', related='reservation_id.currency_id')
    tax_ids = fields.Many2many(
        'account.tax', string='Pajak', domain=[('type_tax_use', '=', 'sale')])
    amount_subtotal = fields.Monetary(
        string='DPP', compute='_compute_amounts', store=True, currency_field='currency_id')
    amount_tax = fields.Monetary(
        string='Jumlah Pajak', compute='_compute_amounts', store=True, currency_field='currency_id')
    amount_total = fields.Monetary(
        string='Total', compute='_compute_amounts', store=True, currency_field='currency_id')
    invoiced = fields.Boolean(string='Sudah Ditagih', default=False, copy=False)
    invoice_line_id = fields.Many2one(
        'account.move.line', string='Baris Invoice', readonly=True, copy=False)

    @api.depends('qty', 'price_unit', 'tax_ids', 'currency_id', 'product_id')
    def _compute_amounts(self):
        for rec in self:
            price = rec.price_unit * rec.qty
            if rec.tax_ids:
                res = rec.tax_ids.compute_all(
                    price, currency=rec.currency_id, quantity=1.0,
                    product=rec.product_id, partner=rec.reservation_id.guest_id)
                rec.amount_subtotal = res['total_excluded']
                rec.amount_tax = sum(t['amount'] for t in res['taxes'])
                rec.amount_total = res['total_included']
            else:
                rec.amount_subtotal = price
                rec.amount_tax = 0.0
                rec.amount_total = price

    @api.constrains('reservation_id')
    def _check_open_reservation(self):
        for rec in self:
            if rec.reservation_id.state not in ('draft', 'confirmed', 'checked_in'):
                raise ValidationError(_(
                    'Charge hanya bisa ditambahkan ke reservasi yang masih terbuka '
                    '(draft/terkonfirmasi/check-in).'))

    @api.model_create_multi
    def create(self, vals_list):
        audit_date = self.env.company.hotel_audit_date
        if audit_date:
            for vals in vals_list:
                d = vals.get('date')
                if d and fields.Date.to_date(d) <= audit_date:
                    raise UserError(_('Tanggal sudah ditutup night audit; charge tidak bisa ditambah.'))
        return super().create(vals_list)

    def write(self, vals):
        audit_date = self.env.company.hotel_audit_date
        for rec in self:
            if rec.invoiced:
                raise UserError(_('Baris folio yang sudah ditagih tidak boleh diubah.'))
            if audit_date and rec.date and rec.date <= audit_date:
                raise UserError(_('Tanggal sudah ditutup night audit; charge tidak bisa diubah.'))
        return super().write(vals)

    def unlink(self):
        if not self.env.user.has_group('hotel.group_manajer'):
            raise UserError(_('Hanya Manajer yang boleh menghapus charge folio.'))
        audit_date = self.env.company.hotel_audit_date
        for rec in self:
            if rec.invoiced:
                raise UserError(_('Baris folio yang sudah ditagih tidak boleh dihapus.'))
            if audit_date and rec.date and rec.date <= audit_date:
                raise UserError(_('Tanggal sudah ditutup night audit; charge tidak bisa dihapus.'))
        return super().unlink()
