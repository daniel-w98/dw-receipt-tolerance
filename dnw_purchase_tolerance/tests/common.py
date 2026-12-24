from odoo.fields import Command
from odoo.tests import TransactionCase

PASS_GROUP = 'dnw_stock_tolerance.dnw_group_pass_tolerance'


class ToleranceCommon(TransactionCase):
    """Own vendor, users, rules and products, so the tests do not depend on demo data."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.dnw_receipt_tolerance_id = False
        cls.company.dnw_unordered_receipt_action = 'allow'
        cls.warehouse = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.company.id)], limit=1)
        cls.kg = cls.env.ref('uom.product_uom_kgm')
        cls.vendor = cls.env['res.partner'].create({'name': 'DNW Test Vendor'})
        cls.worker = cls._new_user('dnw_worker', 'stock.group_stock_user')
        cls.permitted = cls._new_user('dnw_permitted', 'stock.group_stock_user', PASS_GROUP)

    @classmethod
    def _new_user(cls, login, *groups):
        """An internal user with exactly these groups."""
        ids = [cls.env.ref(group).id for group in ('base.group_user', *groups)]
        return cls.env['res.users'].create(
            # Odoo itself posts a message about a backorder and needs an address for it
            {'name': login, 'login': login, 'email': f'{login}@example.com', 'groups_id': [Command.set(ids)]})

    @classmethod
    def _rule(cls, over=5, under=0.5, action='warn', **values):
        return cls.env['dnw.stock.tolerance'].create({
            'name': f'{over}/{under}/{action}', 'over_percent': over,
            'under_percent': under, 'action': action, **values})

    @classmethod
    def _product(cls, name='DNW Sheet', rule=None, **values):
        product = cls.env['product.product'].create({
            'name': name, 'type': 'product', 'uom_id': cls.kg.id,
            'purchase_method': 'receive', **values})
        if rule:
            product.dnw_receipt_tolerance_id = rule
        return product

    def _skip_with_quality(self):
        """With Quality installed, plain Odoo refuses any receipt of a user without Inventory
        rights (it reads the quality checks), so there is nothing of ours to test then."""
        if 'quality.check' in self.env:
            self.skipTest('plain Odoo refuses this user when Quality is installed')

    def _order(self, *lines, vendor=None, **values):
        """A confirmed purchase order for (product, quantity) pairs."""
        order = self.env['purchase.order'].create({
            'partner_id': (vendor or self.vendor).id,
            'order_line': [Command.create(
                {'product_id': product.id, 'product_qty': qty, 'price_unit': 1})
                for product, qty in lines],
            **values})
        order.button_confirm()
        return order

    def _receipt(self, order):
        """The open receipt of the order."""
        return order.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))

    def _fill(self, picking, *quantities):
        for move, quantity in zip(picking.move_ids.sorted('id'), quantities):
            move.quantity = quantity

    def _split_receipt(self, picking):
        """Odoo 17 has no Split button: what is not on this receipt goes to a second open one."""
        move = picking.move_ids
        rest = self.env['stock.move'].create(move._split(move.product_uom_qty - move.quantity))
        rest._action_confirm(merge=False)
        rest.picking_id = picking.copy({'move_ids': [], 'move_line_ids': []})
        rest._action_assign()

    def _add_move(self, picking, product, quantity):
        """A line added to the receipt by hand, without a link to the order."""
        move = self.env['stock.move'].create({
            'name': product.name, 'product_id': product.id, 'product_uom_qty': 0,
            'product_uom': product.uom_id.id,
            'picking_id': picking.id, 'company_id': picking.company_id.id,
            'location_id': picking.location_id.id,
            'location_dest_id': picking.location_dest_id.id})
        move.quantity = quantity
        return move

    def _validate(self, pickings, user=None, **context):
        """Press Validate. Returns 'done' or the model of the window that opens."""
        self.env.flush_all()
        self.env.invalidate_all()
        result = pickings.with_user(user or self.worker).with_context(**context).button_validate()
        if isinstance(result, dict):
            return result['res_model']
        return 'done'

    def _open_warning(self, pickings, user=None):
        """Press Validate and return the window as the web client would use it."""
        user = user or self.worker
        self.env.invalidate_all()
        action = pickings.with_user(user).button_validate()
        self.assertEqual(action['res_model'], 'dnw.stock.tolerance.warning')
        return self.env[action['res_model']].with_user(user).with_context(
            action['context']).browse(action['res_id'])

    def _continue(self, pickings, user=None, reason='Vendor sent a full coil'):
        warning = self._open_warning(pickings, user)
        warning.reason = reason
        return warning.action_continue()

    def _bodies(self, record):
        return ' '.join(record.message_ids.mapped('body'))
