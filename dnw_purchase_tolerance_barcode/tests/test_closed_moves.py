from odoo.addons.dnw_purchase_tolerance.tests.common import ToleranceCommon
from odoo.exceptions import AccessError
from odoo.fields import Command
from odoo.tests import tagged


@tagged('post_install', '-at_install')
class TestClosedMoves(ToleranceCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rule = cls._rule()
        cls.product_a = cls._product('DNW A', rule=cls.rule)
        cls.product_b = cls._product('DNW B', rule=cls.rule)

    def _entered(self, *quantities, products=None):
        """A receipt of 1,000 per product with what Barcode saved. None: nothing entered."""
        products = products or (self.product_a, self.product_b)
        order = self._order(*[(product, 1000) for product, _qty in zip(products, quantities)])
        picking = self._receipt(order)
        for move, quantity in zip(picking.move_ids.sorted('id'), quantities):
            if quantity is not None:
                move.quantity = quantity
                move.picked = True
        return order, picking

    def _closed(self, pickings, user=None):
        """Ask as the Barcode screen does."""
        self.env.invalidate_all()
        ids = pickings.with_user(user or self.worker).dnw_get_barcode_closed_move_ids()
        return self.env['stock.move'].browse(ids)

    def _barcode_validate(self, pickings):
        """The validation call of the Barcode screen."""
        return self._validate(
            pickings, skip_backorder=True, display_detailed_backorder=True, barcode_trigger=True)

    def test_bar_02_all_short_lines_close(self):
        order, picking = self._entered(998, 996)
        self.assertEqual(self._closed(picking), picking.move_ids)
        self.assertEqual(self._barcode_validate(picking), 'done')
        self.assertEqual(picking.state, 'done')
        self.assertEqual(order.picking_ids, picking, 'no backorder')

    def test_bar_03_only_some_lines_close(self):
        order, picking = self._entered(998, 900)
        self.assertEqual(self._closed(picking).product_id, self.product_a)
        self.assertEqual(self._barcode_validate(picking), 'done')
        backorder = self._receipt(order)
        self.assertEqual(backorder.move_ids.product_id, self.product_b)
        self.assertEqual(backorder.move_ids.product_uom_qty, 100)

    def test_bar_03_nothing_entered_on_a_line(self):
        order, picking = self._entered(998, None)
        self.assertEqual(self._closed(picking).product_id, self.product_a)
        self._barcode_validate(picking)
        self.assertEqual(self._receipt(order).move_ids.product_uom_qty, 1000)

    def test_bar_02_too_much_on_another_line(self):
        _order, picking = self._entered(998, 1080)
        self.assertEqual(self._closed(picking).product_id, self.product_a)
        self.assertEqual(self._barcode_validate(picking), 'dnw.stock.tolerance.warning')

    def test_bar_04_same_as_the_server_limit(self):
        for quantity, closes in ((995, True), (994.9, False), (1000, False)):
            with self.subTest(quantity):
                _order, picking = self._entered(quantity)
                self.assertEqual(bool(self._closed(picking)), closes)

    def test_bar_05_nothing_to_close(self):
        plain = self._product('DNW Plain')
        billed = self._product('DNW Billed', rule=self.rule, purchase_method='purchase')
        _order, picking = self._entered(998, 998, products=(plain, billed))
        self.assertFalse(self._closed(picking))

    def test_bar_05_nothing_entered_at_all(self):
        _order, picking = self._entered(None, None)
        self.assertFalse(self._closed(picking))

    def test_bar_05_goods_expected_on_another_receipt(self):
        order, picking = self._entered(900)
        self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
        first = self._receipt(order)
        first.move_ids.quantity = 50
        first.move_ids.picked = True
        first.with_user(self.worker).action_split_transfer()
        second = order.picking_ids - picking - first
        self.assertTrue(second)
        self.assertFalse(self._closed(first))

    def test_bar_02_split_move(self):
        """998 and the rest of 2 on two moves of the same order line."""
        order, picking = self._entered(998)
        move = picking.move_ids
        rest = self.env['stock.move'].create(move._split(2))
        rest._action_confirm(merge=False)
        self.assertEqual(len(picking.move_ids), 2)
        self.assertEqual(self._closed(picking), picking.move_ids)
        self.assertEqual(self._barcode_validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)
        self.assertEqual(order.order_line.qty_received, 998)
        self.assertEqual(rest.state, 'cancel')

    def test_bar_02_screen_left_and_opened_again(self):
        """Odoo's own call when the Barcode screen is left, then the question again."""
        order, picking = self._entered(998)
        # Odoo 20 itself needs purchase rights here, also without this module
        buyer = self._new_user('dnw_both', 'stock.group_stock_user', 'purchase.group_purchase_user')
        picking.move_ids.with_user(buyer).post_barcode_process(
            {picking.move_ids.id: {'quantity_done': 998, 'reserved_uom_qty': 1000}})
        self.assertEqual(self._closed(picking), picking.move_ids)
        self.assertEqual(self._barcode_validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)

    def test_bar_06_without_purchase_rights(self):
        self.assertFalse(self.worker.has_group('purchase.group_purchase_user'))
        _order, picking = self._entered(998)
        self.assertEqual(self._closed(picking), picking.move_ids)

    def test_bar_06_without_access_to_the_transfer(self):
        _order, picking = self._entered(998)
        for user in (self._new_user('dnw_plain'), self.env['res.users'].create({
                'name': 'dnw_portal', 'login': 'dnw_portal',
                'group_ids': [Command.set(self.env.ref('base.group_portal').ids)]})):
            with self.subTest(user.login), self.assertRaises(AccessError):
                self._closed(picking, user)

    def test_bar_08_batch_skips_the_empty_receipt(self):
        if 'stock.picking.batch' not in self.env:
            self.skipTest('needs the app Batch Transfers')
        order_a, first = self._entered(998)
        order_b, second = self._entered(900, products=(self.product_b,))
        _order, empty = self._entered(None)
        pickings = first + second + empty
        self.assertEqual(self._closed(pickings), first.move_ids)
        batch = self.env['stock.picking.batch'].create(
            {'picking_ids': [Command.set(pickings.ids)]})
        batch.action_confirm()
        batch.with_user(self.worker).with_context(skip_backorder=True).action_done()
        self.assertEqual(first.state, 'done')
        self.assertEqual(order_a.picking_ids, first)
        self.assertEqual(self._receipt(order_b).move_ids.product_uom_qty, 100)
