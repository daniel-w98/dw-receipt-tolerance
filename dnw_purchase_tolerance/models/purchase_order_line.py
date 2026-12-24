from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_round

SAVED_FIELDS = {
    'dnw_tolerance_set', 'dnw_tolerance_over', 'dnw_tolerance_under', 'dnw_tolerance_action'}


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    dnw_tolerance_set = fields.Boolean(string='Has Tolerance', readonly=True, copy=False)
    dnw_tolerance_over = fields.Float(string='Allowed Over (%)', readonly=True, copy=False)
    dnw_tolerance_under = fields.Float(string='Allowed Under (%)', readonly=True, copy=False)
    dnw_tolerance_action = fields.Selection(
        [('allow', 'Allow'), ('warn', 'Warn'), ('block', 'Block')],
        string='Tolerance Action', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        """A line added to an approved order gets its limits at once."""
        for vals in vals_list:
            self._dnw_check_saved_fields(vals)
        lines = super().create(vals_list)
        lines.filtered(lambda line: line.order_id.state in ('purchase', 'done'))._dnw_save_tolerance()
        return lines

    def write(self, vals):
        """A new product on an approved line means new limits."""
        self._dnw_check_saved_fields(vals)
        changed = self.browse()
        if 'product_id' in vals:
            changed = self.filtered(lambda line: line.product_id.id != vals['product_id'])
        result = super().write(vals)
        changed.filtered(lambda line: line.order_id.state in ('purchase', 'done'))._dnw_save_tolerance()
        return result

    def _dnw_check_saved_fields(self, vals):
        """Only this module, with system rights, may set the saved limits."""
        if not self.env.su and SAVED_FIELDS & vals.keys():
            raise UserError(_("The saved tolerance limits cannot be changed by hand."))

    def _dnw_get_rule(self):
        """The first rule of product, category and its parents, vendor, then company."""
        company = self.company_id
        line = self.with_company(company)
        categories = []
        category = line.product_id.categ_id
        while category:
            categories.append(category)
            category = category.parent_id
        owners = [
            line.product_id, *categories,
            line.order_id.partner_id.commercial_partner_id, line.company_id]
        for owner in owners:
            rule = owner.dnw_receipt_tolerance_id
            if rule and rule.active and (not rule.company_id or rule.company_id == company):
                return rule
        return self.env['dnw.stock.tolerance']

    def _dnw_save_tolerance(self):
        """Copy the rule of the order's company to the lines."""
        # sudo: the saved fields are closed to users
        for line in self.sudo().filtered('product_id'):
            rule = line._dnw_get_rule()
            line.write({
                'dnw_tolerance_set': bool(rule),
                'dnw_tolerance_over': rule.over_percent,
                'dnw_tolerance_under': rule.under_percent,
                'dnw_tolerance_action': rule.action,
            })

    def _dnw_get_uom(self):
        """The smaller of the order unit and the product unit, so a large unit loses nothing."""
        return min(self.product_uom, self.product_id.uom_id, key=lambda uom: uom.factor_inv)

    def _dnw_to_uom(self, quantity):
        """A quantity in the order unit, expressed in the unit of the limits."""
        return self.product_uom._compute_quantity(quantity, self._dnw_get_uom(), round=False)

    def _dnw_get_received_before(self):
        """What earlier transfers brought in, in the unit of the limits.

        Odoo keeps it in the order unit with a few decimals, where 50 pieces become 4.17 dozen.
        With two units it is counted again from the transfers, by the rules of
        `_compute_qty_received`.
        """
        uom = self._dnw_get_uom()
        if self.product_uom == self.product_id.uom_id or self.qty_received_method != 'stock_moves':
            return self._dnw_to_uom(self.qty_received)
        total = 0
        for move in self._get_po_line_moves().filtered(lambda m: m.state == 'done'):
            origin = move.origin_returned_move_id
            if move._is_purchase_return():
                if not origin or move.to_refund:
                    total -= move._dnw_get_quantity(uom)
            elif not (
                    (origin and origin._is_dropshipped() and not move._is_dropshipped_returned())
                    or (origin and origin._is_purchase_return() and not move.to_refund)):
                total += move._dnw_get_quantity(uom)
        return total

    def _dnw_get_limit(self, percent, rounding_method):
        """The ordered quantity moved by a percentage, rounded to the precision of the unit."""
        return float_round(
            self._dnw_to_uom(self.product_qty) * (1 + percent / 100),
            precision_rounding=self._dnw_get_uom().rounding, rounding_method=rounding_method)
