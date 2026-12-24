from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    dnw_receipt_tolerance_id = fields.Many2one(
        related='company_id.dnw_receipt_tolerance_id', readonly=False)
    dnw_unordered_receipt_action = fields.Selection(
        related='company_id.dnw_unordered_receipt_action', readonly=False)
