from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ToleranceCommon

WINDOW = 'dnw.stock.tolerance.warning'


@tagged('post_install', '-at_install')
class TestReceiptExcess(ToleranceCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.buyer = cls._new_user(
            'dnw_buyer', 'stock.group_stock_user', 'purchase.group_purchase_user')
        cls.warn = cls._product('DNW Warn', rule=cls._rule())
        cls.block = cls._product('DNW Block', rule=cls._rule(action='block'))

    def _filled(self, product, quantity, ordered=1000):
        order = self._order((product, ordered))
        picking = self._receipt(order)
        self._fill(picking, quantity)
        return order, picking

    def test_tol_07_on_the_limit_and_above(self):
        order, picking = self._filled(self.warn, 1050)
        self.assertEqual(self._validate(picking), 'done')
        order, picking = self._filled(self.warn, 1050.5)
        self.assertEqual(self._validate(picking), WINDOW)

    def test_tol_07_limit_rounded_down(self):
        self.kg.rounding = 1
        product = self._product(rule=self._rule(over=0.05, action='block'))
        order, picking = self._filled(product, 1001)
        with self.assertRaises(UserError):
            self._validate(picking)
        self._fill(picking, 1000)
        self.assertEqual(self._validate(picking), 'done')

    def test_tol_07_part_receipts_are_added(self):
        for second, blocked in ((420, False), (460, True)):
            with self.subTest(second):
                order, picking = self._filled(self.block, 600)
                self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
                backorder = self._receipt(order)
                self._fill(backorder, second)
                if blocked:
                    with self.assertRaisesRegex(UserError, '1,060.00 kg, but only 1,050.00 kg'):
                        self._validate(backorder)
                    self._fill(backorder, 398)
                self.assertEqual(self._validate(backorder), 'done')

    def test_tol_08_warn_go_back_and_continue(self):
        order, picking = self._filled(self.warn, 1080)
        warning = self._open_warning(picking)
        self.assertEqual(
            warning.line_ids.description,
            'DNW Warn: ordered 1,000.00 kg, allowed up to 1,050.00 kg, '
            'this receipt brings the total to 1,080.00 kg.')
        # Go back only closes the window
        self.assertEqual(picking.state, 'assigned')
        self.assertNotIn('outside the limits', self._bodies(picking))
        with self.assertRaisesRegex(UserError, 'Please give a reason.'):
            warning.action_continue()
        warning.reason = 'Full coil'
        warning.action_continue()
        self.assertEqual(picking.state, 'done')
        for record in (picking, order):
            body = self._bodies(record)
            self.assertIn(f'dnw_worker accepted {picking.name} outside the limits. '
                          'Reason: Full coil', body)
            self.assertIn('total to 1,080.00 kg', body)

    def test_tol_08_continue_then_backorder_question(self):
        other = self._product('DNW Bar')
        order = self._order((self.warn, 1000), (other, 10))
        picking = self._receipt(order)
        self._fill(picking, 1080, 5)
        result = self._continue(picking)
        self.assertEqual(result['res_model'], 'stock.backorder.confirmation')
        backorder = self.env[result['res_model']].with_user(self.worker).with_context(
            result['context']).create({})
        backorder.process()
        self.assertEqual(picking.state, 'done')
        self.assertIn('Reason: Vendor sent a full coil', self._bodies(picking))

    def test_tol_08_block_and_permission(self):
        order, picking = self._filled(self.block, 1080)
        with self.assertRaisesRegex(
                UserError, "DNW Block: the total would be 1,080.00 kg, but only 1,050.00 kg is "
                           "allowed. Reduce the quantity, or ask someone with the permission "
                           "'Pass tolerance limits'."):
            self._validate(picking)
        self.assertEqual(picking.state, 'assigned')
        self._continue(picking, self.permitted)
        self.assertEqual(picking.state, 'done')
        self.assertIn('dnw_permitted accepted', self._bodies(order))

    def test_tol_08_several_receipts_together(self):
        first, picking_warn = self._filled(self.warn, 1080)
        second, picking_block = self._filled(self.block, 1080)
        pickings = picking_warn | picking_block
        with self.assertRaisesRegex(UserError, f'{picking_block.name} - DNW Block'):
            self._validate(pickings)
        self.assertEqual(pickings.mapped('state'), ['assigned', 'assigned'])
        warning = self._open_warning(pickings, self.permitted)
        self.assertEqual(len(warning.line_ids), 2, 'one window for all receipts')
        warning.reason = 'ok'
        warning.action_continue()
        self.assertEqual(pickings.mapped('state'), ['done', 'done'])
        self.assertIn('DNW Warn', self._bodies(picking_warn))
        self.assertNotIn('DNW Block', self._bodies(picking_warn))

    def test_tol_07_two_transfers_one_line(self):
        order, picking = self._filled(self.block, 1000)
        picking.move_ids.picked = True
        picking.move_ids.quantity = 600
        self._split_receipt(picking)
        both = order.picking_ids
        self.assertEqual(len(both), 2)
        for move, quantity in zip(both.move_ids.sorted('id'), (600, 460)):
            move.quantity = quantity
        with self.assertRaises(UserError):
            self._validate(both)

    def test_tol_05_second_line_same_product(self):
        order, picking = self._filled(self.block, 1000)
        self._add_move(picking, self.block, 500)
        with self.assertRaisesRegex(UserError, '1,500.00 kg'):
            self._validate(picking)

    def test_tol_09_code_and_api(self):
        order, picking = self._filled(self.block, 1080)
        picking.move_ids.picked = True
        for user in (self.worker, self.permitted):
            with self.assertRaises(UserError):
                picking.move_ids.with_user(user)._action_done()
        with self.assertRaises(UserError):
            picking.with_user(self.permitted)._action_done()

    def test_tol_09_marker_alone_does_not_pass(self):
        order, picking = self._filled(self.block, 1080)
        picking.move_ids.picked = True
        with self.assertRaises(UserError):
            self._validate(picking, self.worker, dnw_skip_tolerance=True)
        with self.assertRaises(UserError):
            picking.move_ids.with_user(self.permitted).with_context(
                dnw_skip_tolerance=True)._action_done()
        self.assertEqual(self._validate(picking, self.permitted, dnw_skip_tolerance=True), WINDOW)
        # a window of another user, or one without a reason, proves nothing
        warning = self._open_warning(picking, self.permitted)
        with self.assertRaises(UserError):
            self._validate(picking, self.worker, dnw_skip_tolerance=warning.id)
        self.assertEqual(
            self._validate(picking, self.permitted, dnw_skip_tolerance=warning.id), WINDOW)
        warning.reason = 'checked'
        self.assertEqual(
            self._validate(picking, self.permitted, dnw_skip_tolerance=warning.id), 'done')

    def test_tol_08_allow_is_not_checked(self):
        product = self._product(rule=self._rule(action='allow'))
        order, picking = self._filled(product, 2000)
        self.assertEqual(self._validate(picking), 'done')

    def test_tol_11_unordered(self):
        extra = self._product('DNW Extra')
        item = self._product('DNW Item')
        for action in ('allow', 'warn', 'block'):
            with self.subTest(action):
                self.company.dnw_unordered_receipt_action = action
                order, picking = self._filled(item, 10, ordered=10)
                self._add_move(picking, extra, 3)
                if action == 'allow':
                    # exactly Odoo, which needs purchase rights to add the line
                    self.assertEqual(self._validate(picking, self.buyer), 'done')
                elif action == 'warn':
                    warning = self._open_warning(picking)
                    self.assertEqual(
                        warning.line_ids.description,
                        'DNW Extra: not on the purchase order, this receipt brings 3.00 kg.')
                    warning.reason = 'sample'
                    warning.action_continue()
                    self.assertEqual(picking.state, 'done')
                    self.assertIn('not on the purchase order', self._bodies(order))
                else:
                    with self.assertRaisesRegex(
                            UserError, 'DNW Extra: this product is not on the purchase order.'):
                        self._validate(picking)
                    self.assertEqual(order.order_line.product_id, item)
                    self._continue(picking, self.permitted)
                    self.assertEqual(picking.state, 'done')

    def test_tol_11_zero_quantity_line_is_unordered(self):
        self.company.dnw_unordered_receipt_action = 'block'
        extra = self._product('DNW Extra')
        item = self._product('DNW Item')
        order, picking = self._filled(item, 10, ordered=10)
        self._add_move(picking, extra, 3)
        self.company.dnw_unordered_receipt_action = 'allow'
        self.assertEqual(self._validate(picking, self.buyer), 'done')
        self.company.dnw_unordered_receipt_action = 'block'
        wizard = self.env['stock.return.picking'].with_context(
            active_id=picking.id, active_model='stock.picking').create({})
        # Odoo 17 proposes to return everything, so only one piece of the item is kept
        for line in wizard.product_return_moves:
            line.quantity = 1 if line.product_id == item else 0
        returned = self.env['stock.picking'].browse(wizard._create_returns()[0])
        returned.move_ids.quantity = 1
        self.assertEqual(self._validate(returned), 'done', 'returns are not checked')
        again = self._order((item, 10))
        receipt = self._receipt(again)
        self._fill(receipt, 10)
        self._add_move(receipt, extra, 1)
        with self.assertRaises(UserError):
            self._validate(receipt)

    def test_tol_05_line_receiving_nothing_is_not_checked(self):
        """The first line is already over its limit. It must not stop the rest of the order."""
        other = self._product('DNW Bar')
        order = self._order((self.block, 1000), (other, 10))
        picking = self._receipt(order)
        self._fill(picking, 1080, 5)
        question = self._continue(picking, self.permitted)
        self.env[question['res_model']].with_user(self.permitted).with_context(
            question['context']).create({}).process()
        backorder = self._receipt(order)
        self._add_move(backorder, self.block, 0)
        backorder.move_ids.filtered(lambda m: m.product_id == other).quantity = 5
        self.assertEqual(self._validate(backorder), 'done')
