from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command

from .stock_move import PASS_GROUP

ACCEPT_FIELDS = {'dnw_accept_reason', 'dnw_accept_user_id', 'dnw_accept_date'}


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    dnw_accept_reason = fields.Text(string='Accept Reason', readonly=True, copy=False)
    dnw_accept_user_id = fields.Many2one(
        'res.users', string='Accepted By', readonly=True, copy=False)
    dnw_accept_date = fields.Datetime(string='Accepted On', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        """Refuse an acceptance given at creation, also through a default in the context."""
        pickings = super().create(vals_list)
        if not self.env.su and any(picking[name] for picking in pickings for name in ACCEPT_FIELDS):
            self._dnw_raise_accept_fields()
        return pickings

    def write(self, vals):
        """Only this module, with system rights, may set who accepted a transfer."""
        if not self.env.su and ACCEPT_FIELDS & vals.keys():
            self._dnw_raise_accept_fields()
        return super().write(vals)

    def _dnw_raise_accept_fields(self):
        """Say why the change is refused."""
        raise UserError(_("Who accepted a transfer, when and why cannot be changed by hand."))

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
