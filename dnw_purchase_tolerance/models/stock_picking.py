from odoo import models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _check_backorder(self):
        """Do not ask about a backorder when every short move closes within tolerance."""
        pickings = super()._check_backorder()
        moves = self.move_ids
        closed = moves._dnw_get_moves_to_close(moves._dnw_get_lines_to_close())
        if not closed:
            return pickings
        return pickings.filtered(lambda picking: any(
            move not in closed and move.state != 'cancel'
            and move.product_uom.compare(
                move._get_picked_quantity() if move.picked else 0, move.product_uom_qty) < 0
            for move in picking.move_ids))
