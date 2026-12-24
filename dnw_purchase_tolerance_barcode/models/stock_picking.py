from odoo import models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def dnw_get_barcode_closed_move_ids(self):
        """The moves that validation will close within tolerance, for the Barcode screen."""
        self.check_access_rights('read')
        self.check_access_rule('read')
        # like a batch, leave out receipts on which nothing was entered
        moves = self.filtered(lambda picking: picking.state not in ('done', 'cancel')
                              and any(picking.move_ids.mapped('picked'))).move_ids
        return moves._dnw_get_moves_to_close(moves._dnw_get_lines_to_close()).ids
