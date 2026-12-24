from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tests import tagged

from .common import ToleranceCommon


@tagged('post_install', '-at_install')
class TestFlows(ToleranceCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rule = cls._rule(action='block')
        cls.product = cls._product(rule=cls.rule)
        cls.customer = cls.env['res.partner'].create({'name': 'DNW Customer'})

    def _installed(self, module):
        if not self.env['ir.module.module'].search_count(
                [('name', '=', module), ('state', '=', 'installed')]):
            self.skipTest(f'{module} is not installed')

    def test_tol_13_two_step_receipt(self):
        self.warehouse.reception_steps = 'two_steps'
        order = self._order((self.product, 1000))
        picking = self._receipt(order)
        self._fill(picking, 998)
        self.assertEqual(self._validate(picking), 'done')
        store = self.env['stock.picking'].search(
            [('move_ids.move_orig_ids', 'in', picking.move_ids.ids)])
        # Odoo 17 makes the next step at confirmation and leaves it at the ordered quantity,
        # so its own backorder question comes there. The rule does not touch it.
        self.assertEqual(store.move_ids.product_uom_qty, 1000)
        self.assertEqual(store.move_ids.quantity, 998)
        self.assertEqual(self._validate(store), 'stock.backorder.confirmation')
        self.assertEqual(self._validate(
            store, skip_backorder=True, picking_ids_not_to_backorder=store.ids), 'done')
        self.assertEqual(store.state, 'done')
        self.assertNotIn('closed within tolerance', self._bodies(store))

    def test_tol_13_transit_vendor_location(self):
        transit = self.env['stock.location'].create(
            {'name': 'DNW Transit', 'usage': 'transit', 'company_id': self.company.id})
        order = self._order((self.product, 10))
        picking = self._receipt(order)
        picking.location_id = transit
        picking.move_ids.location_id = transit
        self._fill(picking, 15)
        with self.assertRaises(UserError):
            self._validate(picking)

    def test_tol_13_receipt_without_order(self):
        self.company.dnw_unordered_receipt_action = 'block'
        supplier = self.env.ref('stock.stock_location_suppliers')
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.warehouse.in_type_id.id, 'location_id': supplier.id,
            'location_dest_id': self.warehouse.lot_stock_id.id,
            'move_ids': [Command.create({
                'name': self.product.name, 'product_id': self.product.id, 'product_uom_qty': 5,
                'location_id': supplier.id,
                'location_dest_id': self.warehouse.lot_stock_id.id})]})
        picking.action_confirm()
        picking.move_ids.quantity = 50
        self.assertEqual(self._validate(picking), 'done')

    def test_tol_13_dropship(self):
        self._installed('stock_dropshipping')
        picking_type = self.env['stock.picking.type'].search(
            [('code', '=', 'dropship'), ('company_id', '=', self.company.id)], limit=1)
        order = self._order(
            (self.product, 1000), picking_type_id=picking_type.id,
            dest_address_id=self.customer.id)
        picking = self._receipt(order)
        self._fill(picking, 1051)
        with self.assertRaises(UserError):
            self._validate(picking)
        self._fill(picking, 998)
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)

    def test_tol_13_subcontracting(self):
        self._installed('mrp_subcontracting_purchase')
        component = self._product('DNW Component')
        self.env['mrp.bom'].create({
            'product_tmpl_id': self.product.product_tmpl_id.id, 'type': 'subcontract',
            'product_uom_id': self.kg.id,
            'subcontractor_ids': [Command.link(self.vendor.id)],
            'bom_line_ids': [Command.create({'product_id': component.id, 'product_qty': 1})]})
        order = self._order((self.product, 1000))
        picking = self._receipt(order)
        self.assertTrue(picking.move_ids.is_subcontract)
        self._fill(picking, 1100)
        with self.assertRaises(UserError):
            self._validate(picking)
        self._fill(picking, 998)
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)

    def _kit_order(self):
        self._installed('mrp')
        kit = self._product('DNW Kit', rule=self.rule)
        first, second = self._product('DNW A'), self._product('DNW B')
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id, 'type': 'phantom', 'product_qty': 1,
            'product_uom_id': self.kg.id,
            'bom_line_ids': [Command.create({'product_id': first.id, 'product_qty': 2}),
                             Command.create({'product_id': second.id, 'product_qty': 1})]})
        self.company.dnw_unordered_receipt_action = 'block'
        order = self._order((kit, 10))
        return order, self._receipt(order), first, second

    def test_tol_12_kit_complete(self):
        order, picking, first, second = self._kit_order()
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
        self.assertEqual(self._validate(picking), 'done')

    def test_tol_12_kit_part_missing(self):
        order, picking, first, second = self._kit_order()
        for move in picking.move_ids:
            move.quantity = 12 if move.product_id == first else 10
        self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
        self.assertEqual(self._receipt(order).move_ids.mapped('product_uom_qty'), [8])

    def _make_to_order(self):
        """A customer delivery that makes Odoo buy the goods for it."""
        route = self.env.ref('stock.route_warehouse0_mto')
        route.active = True
        buy = self.warehouse.buy_pull_id.route_id
        self.product.route_ids = route | buy
        self.product.seller_ids = [Command.create({'partner_id': self.vendor.id})]
        stock = self.warehouse.lot_stock_id
        customers = self.env.ref('stock.stock_location_customers')
        delivery = self.env['stock.picking'].create({
            'picking_type_id': self.warehouse.out_type_id.id, 'location_id': stock.id,
            'location_dest_id': customers.id, 'partner_id': self.customer.id,
            'move_ids': [Command.create({
                'name': self.product.name, 'product_id': self.product.id, 'product_uom_qty': 1000,
                'procure_method': 'make_to_order', 'location_id': stock.id,
                'location_dest_id': customers.id})]})
        delivery.action_confirm()
        order = self.env['purchase.order'].search([('partner_id', '=', self.vendor.id)])
        order.button_confirm()
        return delivery, order

    def test_tol_15_waiting_delivery_is_told(self):
        delivery, order = self._make_to_order()
        picking = self._receipt(order)
        self._fill(picking, 998)
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(delivery.move_ids.product_uom_qty, 1000, 'the delivery is not changed')
        self.assertNotEqual(delivery.state, 'cancel')
        self.assertIn(
            f'{picking.name} ({order.name}) closed 2.00 kg of DNW Sheet short, within tolerance. '
            'No more is coming from that order line. Check whether this delivery can go out '
            'with less.', self._bodies(delivery))

    def test_tol_15_no_linked_delivery(self):
        order = self._order((self.product, 1000))
        picking = self._receipt(order)
        self._fill(picking, 998)
        self.assertEqual(self._validate(picking), 'done')
        self.assertNotIn('can go out with less', self._bodies(picking))
