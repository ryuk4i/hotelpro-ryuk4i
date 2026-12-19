from odoo import models, fields


class ResCompany(models.Model):
    _inherit = 'res.company'

    hotel_dp_percent = fields.Float(string='Persen DP Hotel', default=30.0)
    hotel_checkout_hour = fields.Float(string='Jam Check-out', default=12.0)
    hotel_audit_date = fields.Date(string='Tanggal Audit Terakhir')
