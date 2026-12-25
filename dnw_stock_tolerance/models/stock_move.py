from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

PASS_GROUP = 'dnw_stock_tolerance.dnw_group_pass_tolerance'


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _dnw_get_problems(self):
        """Hook: each flow module lists here the limits that these moves pass.

        A problem is a dict with `vals` (values of a warning window line), `action`
        ('warn' or 'block'), `pickings` and `order`.
        """
        return []

    def _dnw_get_warning(self):
        """The window in which the current user gave a reason for these transfers.

        It is read from the database, because a context value alone proves nothing.
        """
        Warning = self.env['dnw.stock.tolerance.warning']
        marker = self.env.context.get('dnw_skip_tolerance')
        if type(marker) is not int:
            return Warning
        warning = Warning.sudo().browse(marker).exists()
        if (warning.create_uid == self.env.user and (warning.reason or '').strip()
                and self.picking_id <= warning.picking_ids):
            return warning
        return Warning

    def _dnw_raise_blocked(self, problems, several):
        """Stop the validation and say what is blocked, with the receipt name if there are several."""
        messages = []
        for problem in problems:
            if problem['action'] != 'block':
                continue
            vals = problem['vals']
            product = self.env['product.product'].browse(vals['product_id']).display_name
            if vals.get('unordered'):
                message = _(
                    "%(product)s: this product is not on the purchase order. Remove it from the "
                    "receipt, or ask someone with the permission 'Pass tolerance limits'.",
                    product=product)
            else:
                unit = self.env['uom.uom'].browse(vals['uom_id']).name
                message = _(
                    "%(product)s: the total would be %(total)s %(unit)s, but only %(allowed)s "
                    "%(unit)s is allowed. Reduce the quantity, or ask someone with the permission "
                    "'Pass tolerance limits'.",
                    product=product, unit=unit,
                    total=formatLang(self.env, vals['total'], dp='Product Unit of Measure'),
                    allowed=formatLang(self.env, vals['allowed'], dp='Product Unit of Measure'))
            if several:
                message = f"{', '.join(problem['pickings'].mapped('name'))} - {message}"
            messages.append(message)
        if messages:
            raise UserError('\n'.join(messages))

    def _dnw_post_accepted(self, problems, warning):
        """Keep in the history who went past a limit, with which quantities and why."""
        for picking in self.picking_id:
            accepted = [problem for problem in problems if picking in problem['pickings']]
            if not accepted:
                continue
            title = _(
                "%(user)s accepted %(receipt)s outside the limits. Reason: %(reason)s",
                user=self.env.user.name, receipt=picking.name, reason=warning.reason.strip())
            lines = self.env['dnw.stock.tolerance.warning.line']
            body = Markup('<br/>').join(
                [title] + [lines.new(problem['vals']).description for problem in accepted])
            # sudo: the acceptance fields are closed to users
            picking.sudo().write({
                'dnw_accept_reason': warning.reason.strip(),
                'dnw_accept_user_id': self.env.uid,
                'dnw_accept_date': fields.Datetime.now(),
            })
            # sudo: a warehouse user may have no access to the order
            picking.sudo().message_post(body=body)
            for order in {problem['order'] for problem in accepted}:
                order.sudo().message_post(body=body)

    def _action_done(self, cancel_backorder=False):
        """Apply a block also to code and API calls: it needs the permission and a reason."""
        problems = self._dnw_get_problems()
        warning = self._dnw_get_warning()
        if not (warning and self.env.user.has_group(PASS_GROUP)):
            self._dnw_raise_blocked(problems, len(self.picking_id) > 1)
        moves = super()._action_done(cancel_backorder=cancel_backorder)
        if problems and warning:
            moves._dnw_post_accepted(problems, warning)
        return moves
