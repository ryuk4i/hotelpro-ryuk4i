from odoo import models, fields


class AccountTax(models.Model):
    _inherit = 'account.tax'

    hotel_is_service_charge = fields.Boolean(string='Service Charge Hotel')
    hotel_is_pbjt = fields.Boolean(string='PBJT Hotel')
