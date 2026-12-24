from collections import defaultdict

from markupsafe import Markup

from odoo import _, models
from odoo.tools.misc import formatLang


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _dnw_get_purchase_order(self):
        """The order of the move, also for a line added to the receipt by hand."""
        picking = self.picking_id
        return self.purchase_line_id.order_id or (
            picking.move_ids.purchase_line_id.order_id or picking.return_id.purchase_id)[:1]

    def _dnw_is_from_vendor(self):
        """A receipt from a vendor, a transit location or a subcontractor."""
        # the field only exists with subcontracting
        return (self.location_id.usage in ('supplier', 'transit')
                or ('is_subcontract' in self._fields and self.is_subcontract))

    def _dnw_get_receipt_moves(self):
        """The moves that bring goods of a purchase order in and that Odoo will really receive."""
        moves = self.filtered(
            lambda move: move.state not in ('done', 'cancel')
            and move._dnw_is_from_vendor() and move._dnw_get_purchase_order())
        picked = moves.picking_id.filtered(lambda picking: any(picking.move_ids.mapped('picked')))
        return moves.filtered(lambda move: move.picked or move.picking_id not in picked)

    def _dnw_is_kit_part(self):
        """A kit part is not the product of its order line and is left to Odoo."""
        return bool(self.purchase_line_id) and self.purchase_line_id.product_id != self.product_id

    def _dnw_get_order_line(self):
        """The order line that this move counts for. Empty for a kit part or an unordered product."""
        line = self.purchase_line_id
        if self._dnw_is_kit_part():
            return line.browse()
        if not line.product_qty:
            line = self._dnw_get_purchase_order().order_line.filtered(
                lambda other: other.product_id == self.product_id and other.product_qty > 0)[:1]
        return line

    def _dnw_get_quantity(self, uom):
        """What this move receives now. Read from the detailed operations, because the move's
        own quantity is rounded in the product unit."""
        lines = self.move_line_ids.filtered('picked') if self.picked else self.move_line_ids
        return sum(
            line.product_uom_id._compute_quantity(line.quantity, uom, round=False)
            for line in lines)

    def _dnw_get_received(self):
        """Yield (order line, total after this validation, moves) for lines receiving something."""
        moves_per_line = self._dnw_get_receipt_moves().grouped(lambda m: m._dnw_get_order_line())
        for line, moves in moves_per_line.items():
            if not line:
                continue
            uom = line._dnw_get_uom()
            now = sum(move._dnw_get_quantity(uom) for move in moves)
            if uom.compare(now, 0) > 0:
                yield line, line._dnw_get_received_before() + now, moves

    def _dnw_get_problems(self):
        """Lines above their allowed quantity, and products that nobody ordered."""
        problems = super()._dnw_get_problems()
        # sudo: a warehouse user may have no access to purchase orders
        moves = self.sudo()
        for line, total, line_moves in moves._dnw_get_received():
            if not line.dnw_tolerance_set or line.dnw_tolerance_action == 'allow':
                continue
            uom = line._dnw_get_uom()
            allowed = line._dnw_get_limit(line.dnw_tolerance_over, 'DOWN')
            if uom.compare(total, allowed) > 0:
                problems.append({
                    'vals': {
                        'product_id': line.product_id.id, 'uom_id': uom.id,
                        'ordered': line._dnw_to_uom(line.product_qty), 'allowed': allowed, 'total': total},
                    'action': line.dnw_tolerance_action,
                    'pickings': line_moves.picking_id,
                    'order': line.order_id,
                })
        unordered = moves._dnw_get_receipt_moves().filtered(
            lambda move: not move._dnw_is_kit_part() and not move._dnw_get_order_line()
            and move._dnw_get_quantity(move.product_id.uom_id) > 0)
        grouped = unordered.grouped(lambda m: (m._dnw_get_purchase_order(), m.product_id))
        for (order, product), product_moves in grouped.items():
            action = order.company_id.dnw_unordered_receipt_action
            if action == 'allow':
                continue
            total = sum(move._dnw_get_quantity(product.uom_id) for move in product_moves)
            problems.append({
                'vals': {
                    'product_id': product.id, 'uom_id': product.uom_id.id,
                    'unordered': True, 'total': total},
                'action': action,
                'pickings': product_moves.picking_id,
                'order': order,
            })
        return problems

    def _action_synch_order(self):
        """An extra product accepted in the window must reach the order, also without purchase
        rights. Every other move keeps the user's own rights."""
        listed = self._dnw_get_warning().line_ids.filtered('unordered').product_id
        accepted = self.filtered(lambda m: m.product_id in listed and not m.purchase_line_id)
        super(StockMove, accepted.sudo())._action_synch_order()
        return super(StockMove, self - accepted)._action_synch_order()

    def _dnw_get_lines_to_close(self):
        """Order lines that are short within tolerance, with the total they reach."""
        lines = {}
        # sudo: a warehouse user may have no access to purchase orders
        for line, total, moves in self.sudo()._dnw_get_received():
            # a line billed on ordered quantity would be paid in full, so it is never closed
            if (not line.dnw_tolerance_set or line.product_id.purchase_method == 'purchase'
                    or not any(moves.mapped('picked'))):
                continue
            # goods still expected on another receipt: the line is not finished
            if line.move_ids.filtered(
                    lambda m: m.state not in ('done', 'cancel') and m._dnw_is_from_vendor()) - self:
                continue
            compare = line._dnw_get_uom().compare
            if (compare(total, line._dnw_to_uom(line.product_qty)) < 0
                    and compare(total, line._dnw_get_limit(-line.dnw_tolerance_under, 'UP')) >= 0):
                lines[line] = total
        return lines

    def _dnw_get_moves_to_close(self, lines):
        """The open moves of the closed lines: none of them may go to a backorder."""
        return self.filtered(
            lambda move: move.state not in ('done', 'cancel')
            and move.sudo()._dnw_get_order_line() in lines)

    def _create_backorder(self):
        """Leave out the closed moves. The marker is only set during validation, not by Split."""
        closed = self.env.context.get('dnw_close_move_ids', [])
        return super(StockMove, self.filtered(lambda m: m.id not in closed))._create_backorder()

    def _action_done(self, cancel_backorder=False):
        """Close short lines within tolerance and write it in the history."""
        lines = self._dnw_get_lines_to_close()
        if not lines:
            return super()._action_done(cancel_backorder=cancel_backorder)
        closed = self._dnw_get_moves_to_close(lines)
        # Odoo would put a move without received quantity in a backorder.
        # propagate_cancel is cleared so that the delivery behind it is not cancelled too.
        empty = closed.filtered(lambda move: not move.picked or move.quantity <= 0)
        empty.write({'propagate_cancel': False})
        empty._action_cancel()
        done = super(StockMove, self.with_context(dnw_close_move_ids=closed.ids))._action_done(
            cancel_backorder=cancel_backorder)
        (done & closed)._dnw_post_closed(lines)
        return done

    def _dnw_post_closed(self, lines):
        """Tell receipts, orders and waiting deliveries that the rest is not coming: one note
        each, with a sentence per closed line."""
        notes = defaultdict(list)
        moves_per_line = self.sudo().grouped(lambda m: m._dnw_get_order_line())
        for line, moves in moves_per_line.items():
            uom = line._dnw_get_uom()
            receipts = moves.picking_id
            ordered, total = line._dnw_to_uom(line.product_qty), lines[line]
            values = {
                'receipt': ', '.join(receipts.mapped('name')),
                'order': line.order_id.name,
                'product': line.product_id.display_name,
                'unit': uom.name,
                'ordered': formatLang(self.env, ordered, dp='Product Unit'),
                'received': formatLang(self.env, total, dp='Product Unit'),
                'missing': formatLang(self.env, ordered - total, dp='Product Unit'),
            }
            sentence = _(
                "%(receipt)s closed within tolerance. %(product)s: ordered %(ordered)s %(unit)s, "
                "received %(received)s %(unit)s. No backorder for the missing %(missing)s "
                "%(unit)s.", **values)
            for record in (*receipts, line.order_id):
                notes[record].append(sentence)
            for delivery in moves._dnw_get_waiting_deliveries():
                notes[delivery].append(_(
                    "%(receipt)s (%(order)s) closed %(missing)s %(unit)s of %(product)s short, "
                    "within tolerance. No more is coming from that order line. Check whether this "
                    "delivery can go out with less.", **values))
        for record, sentences in notes.items():
            record.message_post(body=Markup('<br/>').join(sentences))

    def _dnw_get_waiting_deliveries(self):
        """Unfinished transfers to a customer that are linked to these moves."""
        seen = self.browse()
        moves = self.move_dest_ids
        while moves:
            seen |= moves
            moves = moves.move_dest_ids - seen
        return seen.filtered(
            lambda move: move.state not in ('done', 'cancel')
            and 'customer' in (move.location_dest_id.usage, move.location_final_id.usage)
        ).picking_id
