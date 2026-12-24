from odoo import _, models
from odoo.fields import Command

from .stock_move import PASS_GROUP


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _pre_action_done_hook(self):
        """Check the limits before Odoo asks its own questions, so a window can still be shown."""
        moves = self.move_ids
        problems = moves._dnw_get_problems()
        if problems:
            blocked = any(problem['action'] == 'block' for problem in problems)
            if blocked and not self.env.user.has_group(PASS_GROUP):
                moves._dnw_raise_blocked(problems, len(self) > 1)
            if not moves._dnw_get_warning():
                return self._dnw_action_warning(problems)
        return super()._pre_action_done_hook()

    def _dnw_action_warning(self, problems):
        """Open the window that lists the problems and asks for a reason."""
        # sudo: nobody may make a window himself. The current user stays its creator.
        warning = self.env['dnw.stock.tolerance.warning'].sudo().create({
            'picking_ids': self.ids,
            'line_ids': [Command.create(problem['vals']) for problem in problems],
        })
        return {
            'name': _('Outside the limits'),
            'type': 'ir.actions.act_window',
            'res_model': warning._name,
            'res_id': warning.id,
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'new',
            # keeps the markers of Odoo and of other modules for the next validation
            'context': dict(self.env.context),
        }
