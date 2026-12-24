from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang


class DnwStockToleranceWarning(models.TransientModel):
    _name = 'dnw.stock.tolerance.warning'
    _description = 'Tolerance Warning'

    picking_ids = fields.Many2many('stock.picking', readonly=True)
    line_ids = fields.One2many('dnw.stock.tolerance.warning.line', 'warning_id', readonly=True)
    reason = fields.Text()

    def write(self, vals):
        """A user only gives the reason. The server alone says what the window covers."""
        if not self.env.su and vals.keys() - {'reason'}:
            raise AccessError(_("Only the reason of this window can be changed."))
        return super().write(vals)

    def action_continue(self):
        """Validate again, now with the reason stored on the server."""
        self.ensure_one()
        if not (self.reason or '').strip():
            raise UserError(_("Please give a reason."))
        return self.picking_ids.with_context(dnw_skip_tolerance=self.id).button_validate()


class DnwStockToleranceWarningLine(models.TransientModel):
    _name = 'dnw.stock.tolerance.warning.line'
    _description = 'Tolerance Warning Line'

    warning_id = fields.Many2one('dnw.stock.tolerance.warning', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product')
    uom_id = fields.Many2one('uom.uom')
    unordered = fields.Boolean()
    ordered = fields.Float(digits='Product Unit of Measure')
    allowed = fields.Float(digits='Product Unit of Measure')
    total = fields.Float(digits='Product Unit of Measure')
    description = fields.Text(string='Problem', compute='_compute_description')

    @api.depends('product_id', 'uom_id', 'unordered', 'ordered', 'allowed', 'total')
    @api.depends_context('lang')
    def _compute_description(self):
        """One sentence per problem, for the window and for the history."""
        for line in self:
            values = {
                'product': line.product_id.display_name,
                'unit': line.uom_id.name,
                'ordered': formatLang(self.env, line.ordered, dp='Product Unit of Measure'),
                'allowed': formatLang(self.env, line.allowed, dp='Product Unit of Measure'),
                'total': formatLang(self.env, line.total, dp='Product Unit of Measure'),
            }
            if line.unordered:
                line.description = _(
                    "%(product)s: not on the purchase order, this receipt brings %(total)s %(unit)s.",
                    **values)
            else:
                line.description = _(
                    "%(product)s: ordered %(ordered)s %(unit)s, allowed up to %(allowed)s %(unit)s, "
                    "this receipt brings the total to %(total)s %(unit)s.",
                    **values)
