from odoo import fields, models

from .product import RECEIPT_TOLERANCE_HELP


class ResPartner(models.Model):
    _inherit = 'res.partner'

    dnw_receipt_tolerance_id = fields.Many2one(
        'dnw.stock.tolerance', string='Receipt Tolerance', company_dependent=True,
        help=RECEIPT_TOLERANCE_HELP)
