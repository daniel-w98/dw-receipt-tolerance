from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    dnw_receipt_tolerance_id = fields.Many2one(
        'dnw.stock.tolerance', string='Default Receipt Tolerance',
        help="Used when the product, category and vendor have no rule. Small shortages then "
             "close without a backorder: a waiting delivery stays short, and a reordering rule "
             "may buy the rest again.")
    dnw_unordered_receipt_action = fields.Selection(
        [('allow', 'Allow'), ('warn', 'Warn'), ('block', 'Block')],
        string='Unordered Products', required=True, default='allow',
        help="What happens when a receipt has a product that is not on the purchase order.")
