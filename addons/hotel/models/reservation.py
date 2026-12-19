import math
from datetime import datetime, time, timedelta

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
    folio_line_ids = fields.One2many('hotel.folio.line', 'reservation_id', string='Baris Folio')
    subtotal_dpp = fields.Monetary(
        string='Subtotal (DPP)', compute='_compute_tax_summary', store=True, currency_field='currency_id')
    service_charge = fields.Monetary(
        string='Service Charge', compute='_compute_tax_summary', store=True, currency_field='currency_id')
    pbjt = fields.Monetary(
        string='PBJT', compute='_compute_tax_summary', store=True, currency_field='currency_id')
    total_tagihan = fields.Monetary(
        string='Total Tagihan', compute='_compute_tax_summary', store=True, currency_field='currency_id')
    corporate_id = fields.Many2one('res.partner', string='Perusahaan', domain=[('is_company', '=', True)])
    invoice_partner_id = fields.Many2one(
        'res.partner', string='Ditagih Kepada', compute='_compute_invoice_partner', store=True)
    actual_checkout = fields.Datetime(string='Waktu Check-out')
    late_hours = fields.Float(string='Keterlambatan (jam)', compute='_compute_late_checkout', store=True)
    late_fee = fields.Monetary(
        string='Denda Late Check-out', compute='_compute_late_checkout', store=True, currency_field='currency_id')
    dp_required = fields.Monetary(
        string='DP Diperlukan', compute='_compute_dp', currency_field='currency_id')
    amount_paid = fields.Monetary(
        string='Sudah Dibayar', compute='_compute_payment', currency_field='currency_id')
    amount_due = fields.Monetary(
        string='Sisa Tagihan', compute='_compute_payment', currency_field='currency_id')
    payment_state = fields.Selection([
        ('not_paid', 'Belum Bayar'), ('partial', 'Sebagian'), ('paid', 'Lunas'),
    ], string='Status Bayar', compute='_compute_payment')
    invoice_ids = fields.One2many('account.move', 'hotel_reservation_id', string='Invoice')
    payment_ids = fields.One2many('account.payment', 'hotel_reservation_id', string='Pembayaran')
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

    def _get_hotel_taxes(self):
        """Ambil record pajak Service Charge dan PBJT (tarif tidak ditulis di kode)."""
        Tax = self.env['account.tax']
        service = Tax.search(
            [('hotel_is_service_charge', '=', True), ('type_tax_use', '=', 'sale')], limit=1)
        pbjt = Tax.search(
            [('hotel_is_pbjt', '=', True), ('type_tax_use', '=', 'sale')], limit=1)
        return service, pbjt

    def _split_amount(self, taxes, amount):
        """Pecah harga nett (sudah termasuk pajak) menjadi DPP, pajak per akun, dan total.

        Faktor penyesuaian diturunkan dari mesin pajak Odoo (compute_all), bukan angka di kode.
        """
        res_unit = taxes.compute_all(
            1.0, currency=self.currency_id, quantity=1.0, partner=self.guest_id)
        factor = res_unit['total_included'] or 1.0
        base = amount / factor
        res = taxes.compute_all(
            base, currency=self.currency_id, quantity=1.0, partner=self.guest_id)
        tax_map = {t['id']: t['amount'] for t in res['taxes']}
        return res['total_excluded'], tax_map, res['total_included']

    @api.depends('night_ids.rate', 'folio_line_ids.price_unit', 'folio_line_ids.qty',
                 'folio_line_ids.tax_ids', 'room_id.room_type_id.is_nett', 'currency_id')
    def _compute_tax_summary(self):
        for rec in self:
            service_tax, pbjt_tax = rec._get_hotel_taxes()
            taxes = service_tax | pbjt_tax
            dpp = service = pbjt = total = 0.0
            if taxes:
                is_nett = rec.room_id.room_type_id.is_nett
                for night in rec.night_ids:
                    if is_nett:
                        n_dpp, tax_map, n_total = rec._split_amount(taxes, night.rate)
                        dpp += n_dpp
                        total += n_total
                        service += tax_map.get(service_tax.id, 0.0)
                        pbjt += tax_map.get(pbjt_tax.id, 0.0)
                    else:
                        res = taxes.compute_all(
                            night.rate, currency=rec.currency_id, quantity=1.0,
                            partner=rec.guest_id)
                        dpp += res['total_excluded']
                        total += res['total_included']
                        for t in res['taxes']:
                            if t['id'] == service_tax.id:
                                service += t['amount']
                            elif t['id'] == pbjt_tax.id:
                                pbjt += t['amount']
                for line in rec.folio_line_ids:
                    line_taxes = line.tax_ids or taxes
                    res = line_taxes.compute_all(
                        line.price_unit * line.qty, currency=rec.currency_id, quantity=1.0,
                        product=line.product_id, partner=rec.guest_id, handle_price_include=False)
                    dpp += res['total_excluded']
                    total += res['total_included']
                    for t in res['taxes']:
                        if t['id'] == service_tax.id:
                            service += t['amount']
                        elif t['id'] == pbjt_tax.id:
                            pbjt += t['amount']
            rec.subtotal_dpp = dpp
            rec.service_charge = service
            rec.pbjt = pbjt
            rec.total_tagihan = total

    @api.depends('corporate_id', 'guest_id')
    def _compute_invoice_partner(self):
        for rec in self:
            rec.invoice_partner_id = rec.corporate_id or rec.guest_id

    @api.depends('actual_checkout', 'checkout_date', 'night_ids.rate')
    def _compute_late_checkout(self):
        for rec in self:
            if not (rec.actual_checkout and rec.checkout_date and rec.night_ids):
                rec.late_hours = 0.0
                rec.late_fee = 0.0
                continue
            hour = self.env.company.hotel_checkout_hour
            deadline = datetime.combine(
                rec.checkout_date, time(hour=int(hour), minute=int(round((hour % 1) * 60))))
            # actual_checkout tersimpan dalam UTC; ubah ke zona waktu pengguna sebelum dibandingkan
            local_actual = fields.Datetime.context_timestamp(
                rec, rec.actual_checkout).replace(tzinfo=None)
            late = (local_actual - deadline).total_seconds() / 3600.0
            rec.late_hours = max(late, 0.0)
            last_rate = rec.night_ids.sorted('date')[-1].rate
            if late <= 0:
                rec.late_fee = 0.0
            elif late <= 3:
                rec.late_fee = last_rate * 0.5
            else:
                rec.late_fee = last_rate

    @api.depends('total_tagihan')
    def _compute_dp(self):
        for rec in self:
            pct = self.env.company.hotel_dp_percent
            dp = math.ceil(rec.total_tagihan * pct / 100.0 / 1000.0) * 1000.0
            rec.dp_required = max(min(dp, rec.total_tagihan), 0.0)

    @api.depends('invoice_ids.amount_total', 'invoice_ids.amount_residual',
                 'invoice_ids.state', 'invoice_ids.move_type', 'total_tagihan')
    def _compute_payment(self):
        for rec in self:
            inv = rec.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.move_type == 'out_invoice')
            paid = sum(inv.mapped(lambda m: m.amount_total - m.amount_residual))
            residual = sum(inv.mapped('amount_residual'))
            rec.amount_paid = paid
            rec.amount_due = residual if inv else rec.total_tagihan
            if inv and residual <= 0:
                rec.payment_state = 'paid'
            elif paid > 0:
                rec.payment_state = 'partial'
            else:
                rec.payment_state = 'not_paid'

    def action_create_invoice(self):
        """Buat dan posting invoice dari malam & charge folio yang belum ditagih."""
        self.ensure_one()
        State = dict(self._fields['state'].selection)
        if self.state in ('draft', 'cancelled', 'no_show'):
            raise UserError(_('Invoice tidak dapat dibuat untuk reservasi berstatus "%s".')
                            % State.get(self.state, self.state))
        nights = self.night_ids.filtered(lambda n: not n.invoiced)
        folios = self.folio_line_ids.filtered(lambda f: not f.invoiced)
        if not nights and not folios:
            raise UserError(_('Tidak ada baris yang belum ditagih pada reservasi ini.'))

        service_tax, pbjt_tax = self._get_hotel_taxes()
        taxes = service_tax | pbjt_tax
        is_nett = self.room_id.room_type_id.is_nett
        income_account = self.env['account.account'].sudo().search(
            [('account_type', '=', 'income')], limit=1)

        line_vals = []
        sources = []
        for night in nights:
            if is_nett and taxes:
                dpp = self._split_amount(taxes, night.rate)[0]
            else:
                dpp = night.rate
            line_vals.append((0, 0, {
                'name': _('Kamar %(room)s - %(date)s') % {'room': night.room_id.name, 'date': night.date},
                'quantity': 1.0,
                'price_unit': dpp,
                'tax_ids': [(6, 0, taxes.ids)],
                'account_id': income_account.id,
            }))
            sources.append(('night', night))
        for folio in folios:
            line_vals.append((0, 0, {
                'name': folio.description or dict(folio._fields['category'].selection).get(folio.category),
                'quantity': folio.qty,
                'price_unit': folio.price_unit,
                'tax_ids': [(6, 0, (folio.tax_ids or taxes).ids)],
                'account_id': income_account.id,
            }))
            sources.append(('folio', folio))

        move = self.env['account.move'].sudo().create({
            'move_type': 'out_invoice',
            'partner_id': (self.invoice_partner_id or self.guest_id).id,
            'invoice_date': fields.Date.context_today(self),
            'invoice_origin': self.name,
            'hotel_reservation_id': self.id,
            'invoice_line_ids': line_vals,
        })
        move.action_post()

        product_lines = move.invoice_line_ids
        for (kind, source), inv_line in zip(sources, product_lines):
            source.write({'invoiced': True, 'invoice_line_id': inv_line.id})
        self._reconcile_payments()
        return True

    def action_register_dp(self, amount=None):
        """Catat pembayaran DP untuk reservasi ini lalu jodohkan ke invoice bila ada."""
        self.ensure_one()
        amount = amount if amount is not None else self.dp_required
        if amount <= 0:
            raise UserError(_('Tidak ada DP yang perlu dibayar.'))
        journal = self.env['account.journal'].search(
            [('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        if not journal:
            journal = self.env['account.journal'].search(
                [('type', '=', 'cash'), ('company_id', '=', self.env.company.id)], limit=1)
        payment = self.env['account.payment'].sudo().create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': self.guest_id.id,
            'amount': amount,
            'journal_id': journal.id,
            'hotel_reservation_id': self.id,
        })
        payment.action_post()
        self._reconcile_payments()
        return True

    def _reconcile_payments(self):
        """Jodohkan kredit piutang dari pembayaran reservasi ini dengan invoice-nya."""
        for rec in self:
            inv = rec.invoice_ids.filtered(
                lambda m: m.state == 'posted' and m.move_type == 'out_invoice')
            if not inv:
                continue
            inv_lines = inv.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable' and not l.reconciled)
            pay_lines = rec.payment_ids.move_id.line_ids.filtered(
                lambda l: l.account_id.account_type == 'asset_receivable'
                and not l.reconciled and l.credit > 0)
            if inv_lines and pay_lines:
                (inv_lines + pay_lines).reconcile()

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
        """checked_in -> checked_out; kamar menjadi kotor; denda late check-out masuk folio."""
        for rec in self:
            if rec.state != 'checked_in':
                raise UserError(_('Hanya reservasi yang sudah check-in yang dapat di-check-out.'))
            if not rec.actual_checkout:
                rec.actual_checkout = fields.Datetime.now()
            rec._apply_late_checkout_fee()
            rec.room_id.write({'status': 'dirty', 'clean_status': 'dirty'})
            rec.write({'state': 'checked_out'})
        return True

    def _apply_late_checkout_fee(self):
        """Varian A: denda late check-out (50% s.d. 3 jam, 100% lebih dari 3 jam) masuk folio + pajak ++."""
        self.ensure_one()
        self._compute_late_checkout()
        if self.late_fee <= 0:
            return
        service_tax, pbjt_tax = self._get_hotel_taxes()
        taxes = service_tax | pbjt_tax
        self.env['hotel.folio.line'].create({
            'reservation_id': self.id,
            'date': fields.Date.context_today(self),
            'category': 'late_check_out',
            'description': _('Denda late check-out (%s jam)') % round(self.late_hours, 2),
            'qty': 1.0,
            'price_unit': self.late_fee,
            'tax_ids': [(6, 0, taxes.ids)],
        })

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
