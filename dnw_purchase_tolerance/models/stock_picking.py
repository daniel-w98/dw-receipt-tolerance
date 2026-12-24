from odoo import models
from odoo.tools import float_compare


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _check_backorder(self):
        """Do not ask about a backorder when every short move closes within tolerance."""
        pickings = super()._check_backorder()
        moves = self.move_ids
        closed = moves._dnw_get_moves_to_close(moves._dnw_get_lines_to_close())
        if not closed:
            return pickings
        digits = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        return pickings.filtered(lambda picking: any(
            move not in closed and move.state != 'cancel'
            and float_compare(
                move._get_picked_quantity() if move.picked else 0, move.product_uom_qty,
                precision_digits=digits) < 0
            for move in picking.move_ids))
