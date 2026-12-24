from odoo import models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def button_approve(self, force=False):
        """Save the limits on the lines, so later changes to a rule leave this order alone."""
        approving = self.filtered(lambda order: order.state != 'purchase')
        result = super().button_approve(force=force)
        approving.filtered(lambda order: order.state == 'purchase').order_line._dnw_save_tolerance()
        return result
