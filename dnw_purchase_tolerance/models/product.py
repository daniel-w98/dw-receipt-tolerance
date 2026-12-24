from odoo import fields, models

RECEIPT_TOLERANCE_HELP = (
    "Limits for receiving. Product comes first, then category, vendor and company.")


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    dnw_receipt_tolerance_id = fields.Many2one(
        'dnw.stock.tolerance', string='Receipt Tolerance', company_dependent=True,
        help=RECEIPT_TOLERANCE_HELP)


class ProductCategory(models.Model):
    _inherit = 'product.category'

    dnw_receipt_tolerance_id = fields.Many2one(
        'dnw.stock.tolerance', string='Receipt Tolerance', company_dependent=True,
        help=RECEIPT_TOLERANCE_HELP)
