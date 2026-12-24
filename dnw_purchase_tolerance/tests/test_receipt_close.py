from odoo.tests import tagged

from .common import ToleranceCommon


@tagged('post_install', '-at_install')
class TestReceiptClose(ToleranceCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rule = cls._rule()
        cls.product = cls._product(rule=cls.rule)

    def _receive(self, quantity, product=None, ordered=1000):
        order = self._order((product or self.product, ordered))
        picking = self._receipt(order)
        self._fill(picking, quantity)
        return order, picking, self._validate(picking)

    def test_tol_01_no_rule_as_odoo(self):
        plain = self._product('DNW Plain')
        order, picking, result = self._receive(998, plain)
        self.assertEqual(result, 'stock.backorder.confirmation')
        order, picking, result = self._receive(15, plain, ordered=10)
        self.assertEqual(result, 'done')
        self.assertEqual(order.order_line.qty_received, 15)

    def test_tol_06_small_shortage_closes(self):
        for quantity in (998, 995):
            with self.subTest(quantity):
                order, picking, result = self._receive(quantity)
                self.assertEqual(result, 'done')
                self.assertEqual(picking.state, 'done')
                self.assertEqual(order.picking_ids, picking, 'no backorder')
                self.assertEqual(order.order_line.product_qty, 1000)
                self.assertEqual(order.order_line.qty_received, quantity)

    def test_tol_06_bigger_shortage_is_asked(self):
        order, picking, result = self._receive(994.9)
        self.assertEqual(result, 'stock.backorder.confirmation')
        self.assertNotIn('closed within tolerance', self._bodies(picking))

    def test_tol_06_under_zero_closes_nothing(self):
        product = self._product(rule=self._rule(under=0))
        order, picking, result = self._receive(999, product)
        self.assertEqual(result, 'stock.backorder.confirmation')

    def test_tol_06_other_line_keeps_backorder(self):
        other = self._product('DNW Bar', rule=self.rule)
        order = self._order((self.product, 1000), (other, 1000))
        picking = self._receipt(order)
        self._fill(picking, 998, 500)
        self.assertEqual(self._validate(picking), 'stock.backorder.confirmation')
        self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
        backorder = self._receipt(order)
        self.assertEqual(backorder.move_ids.product_id, other)
        self.assertEqual(backorder.move_ids.product_uom_qty, 500)

    def test_tol_06_operation_type_always(self):
        self.warehouse.in_type_id.create_backorder = 'always'
        order, picking, result = self._receive(998)
        self.assertEqual(result, 'done')
        self.assertEqual(order.picking_ids, picking)

    def test_tol_06_split_button_as_odoo(self):
        order = self._order((self.product, 1000))
        picking = self._receipt(order)
        self._fill(picking, 998)
        picking.move_ids.picked = True
        self._split_receipt(picking.with_user(self.worker))
        self.assertEqual(sorted(order.picking_ids.move_ids.mapped('product_uom_qty')), [2, 998])

    def test_tol_05_dozen_ordered_pieces_received(self):
        unit = self.env.ref('uom.product_uom_unit')
        dozen = self.env.ref('uom.product_uom_dozen')
        product = self._product(rule=self._rule(under=1), uom_id=unit.id)
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [(0, 0, {
                'product_id': product.id, 'product_qty': 100, 'product_uom': dozen.id,
                'price_unit': 1})]})
        order.button_confirm()
        picking = self._receipt(order)
        move = picking.move_ids
        self.assertEqual(move.product_uom, unit, 'the order is in dozens, the receipt in pieces')
        move.quantity = 1190
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)

    def test_tol_05_unpicked_quantity_not_counted(self):
        order = self._order((self.product, 1000))
        picking = self._receipt(order)
        move = picking.move_ids
        move.quantity = 1000
        line = move.move_line_ids
        line.picked = False
        line.copy({'quantity': 998, 'picked': True})
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.order_line.qty_received, 998)
        self.assertEqual(order.picking_ids, picking)

    def test_tol_05_only_picked_product_is_checked(self):
        other = self._product('DNW Bar', rule=self.rule)
        order = self._order((self.product, 100), (other, 100))
        picking = self._receipt(order)
        first, second = picking.move_ids.sorted('id')
        first.quantity, second.quantity = 200, 100
        first.picked, second.picked = False, True
        self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
        self.assertEqual(self._receipt(order).move_ids.product_id, self.product)
        self.assertEqual(order.order_line.mapped('qty_received'), [0, 100])

    def test_tol_05_unpicked_move_of_closed_line(self):
        """A second open move of a closed line must not go to a backorder."""
        order = self._order((self.product, 1000))
        picking = self._receipt(order)
        picking.move_ids.quantity = 998
        picking.move_ids.picked = True
        second = self._add_move(picking, self.product, 0)
        second.purchase_line_id = order.order_line
        second.product_uom_qty = 5
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)
        self.assertEqual(second.state, 'cancel')

    def test_tol_05_return_lowers_received(self):
        order, picking, result = self._receive(1000)
        wizard = self.env['stock.return.picking'].with_context(
            active_id=picking.id, active_model='stock.picking').create({})
        wizard.product_return_moves.quantity = 4
        returned = self.env['stock.picking'].browse(wizard._create_returns()[0])
        returned.move_ids.quantity = 4
        self.assertEqual(self._validate(returned), 'done', 'a return is not checked')
        self.assertEqual(order.order_line.qty_received, 996)

    def test_tol_10_note_only_after_validation(self):
        order, picking, result = self._receive(998)
        for record in (picking, order):
            body = self._bodies(record)
            self.assertIn('closed within tolerance', body)
            self.assertIn('ordered 1,000.00 kg, received 998.00 kg', body)
            self.assertIn('No backorder for the missing 2.00 kg', body)

    def test_tol_10_note_without_backorder_type(self):
        self.warehouse.in_type_id.create_backorder = 'never'
        order, picking, result = self._receive(998)
        self.assertIn('closed within tolerance', self._bodies(picking))

    def test_tol_14_billed_on_ordered_is_not_closed(self):
        product = self._product(rule=self.rule, purchase_method='purchase')
        order, picking, result = self._receive(998, product)
        self.assertEqual(result, 'stock.backorder.confirmation')
        other, picking, result = self._receive(1080, product)
        self.assertEqual(result, 'dnw.stock.tolerance.warning', 'the excess check still applies')

    def test_user_without_email_address(self):
        """Odoo refuses messages of a user without an address. Ours must not stop a receipt."""
        self.worker.email = False
        order = self._order((self._product(rule=self._rule()), 1000))
        picking = self._receipt(order)
        self._fill(picking, 996)
        self.assertEqual(self._validate(picking), 'done')
        self.assertIn('closed within tolerance', self._bodies(order))
        order = self._order((self._product(rule=self._rule()), 1000))
        picking = self._receipt(order)
        self._fill(picking, 1100)
        self._continue(picking)
        self.assertEqual(picking.state, 'done')
