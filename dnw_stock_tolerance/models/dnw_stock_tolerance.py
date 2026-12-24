from odoo import fields, models


class DnwStockTolerance(models.Model):
    _name = 'dnw.stock.tolerance'
    _description = 'Tolerance Rule'
    _order = 'name, id'

    name = fields.Char(required=True, help='A short name, for example "Steel 5%".')
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', string='Company',
        help='Leave empty to use the rule in all companies.')
    over_percent = fields.Float(
        string='Allowed Over (%)',
        help='How much more than ordered is accepted. 5 means 5%.')
    under_percent = fields.Float(
        string='Allowed Under (%)',
        help='A shortage up to this percentage closes the line without a backorder.')
    action = fields.Selection(
        [('allow', 'Allow'), ('warn', 'Warn'), ('block', 'Block')],
        required=True, default='warn',
        help='What happens above the allowed quantity.')

    _over_positive = models.Constraint(
        'CHECK (over_percent >= 0)',
        'Allowed Over (%) must be 0 or more.')
    _under_range = models.Constraint(
        'CHECK (under_percent >= 0 AND under_percent <= 100)',
        'Allowed Under (%) must be between 0 and 100.')
