from odoo import models, fields


class AccountMove(models.Model):
    _inherit = 'account.move'

    hotel_reservation_id = fields.Many2one('hotel.reservation', string='Reservasi Hotel')


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    hotel_reservation_id = fields.Many2one('hotel.reservation', string='Reservasi Hotel')
