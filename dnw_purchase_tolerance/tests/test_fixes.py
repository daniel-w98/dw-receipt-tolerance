"""One test for each decision taken after quality assurance."""
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import tagged

from .common import ToleranceCommon

WINDOW = 'dnw.stock.tolerance.warning'


@tagged('post_install', '-at_install')
class TestFixes(ToleranceCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warn = cls._product('DNW Warn', rule=cls._rule())

    def _filled(self, product, quantity, ordered=1000):
        order = self._order((product, ordered))
        picking = self._receipt(order)
        self._fill(picking, quantity)
        return order, picking

    def test_tol_06_open_receipt_stops_the_close(self):
        order, picking = self._filled(self.warn, 600)
        picking.move_ids.picked = True
        self._split_receipt(picking)
        rest = order.picking_ids - picking
        rest.move_ids.quantity = 0
        self._fill(picking, 998)
        # 998 is within tolerance, but 400 kg are still expected on the other receipt
        self.assertEqual(self._validate(picking), 'done')
        self.assertNotIn('closed within tolerance', self._bodies(order))
        self.assertEqual(rest.state, 'assigned')

    def test_tol_06_two_receipts_validated_together_close(self):
        order, picking = self._filled(self.warn, 600)
        picking.move_ids.picked = True
        self._split_receipt(picking)
        both = order.picking_ids
        for move, quantity in zip(both.move_ids.sorted('id'), (600, 398)):
            move.quantity = quantity
        self.assertEqual(self._validate(both), 'done')
        self.assertIn('closed within tolerance', self._bodies(order))

    def test_tol_10_two_receipts_closed_together_both_get_the_note(self):
        order, picking = self._filled(self.warn, 600)
        picking.move_ids.picked = True
        self._split_receipt(picking)
        rest = order.picking_ids - picking
        rest.move_ids.quantity = 398
        self.assertEqual(self._validate(picking | rest), 'done')
        for record in (picking, rest, order):
            notes = record.message_ids.filtered(lambda m: 'closed within tolerance' in (m.body or ''))
            self.assertEqual(len(notes), 1, record.name)
            self.assertIn(picking.name, notes.body)
            self.assertIn(rest.name, notes.body)

    def test_tol_07_dozens_count_like_odoo_after_returns(self):
        """The own count of earlier receipts follows Odoo's rules, only without the rounding."""
        unit, dozen = self.env.ref('uom.product_uom_unit'), self.env.ref('uom.product_uom_dozen')
        product = self._product('DNW Dozen', rule=self._rule(over=0, action='block'), uom_id=unit.id)
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({
                'product_id': product.id, 'product_qty': 10, 'product_uom': dozen.id,
                'price_unit': 1})]})
        order.button_confirm()
        line = order.order_line
        picking = self._receipt(order)
        self._fill(picking, 50)
        self._validate(picking, skip_backorder=True)
        self.assertEqual(line._dnw_get_received_before(), 50)
        for to_refund, expected in ((False, 50), (True, 43)):
            wizard = self.env['stock.return.picking'].with_context(
                active_id=picking.id, active_model='stock.picking').create({})
            wizard.product_return_moves.write({'quantity': 7, 'to_refund': to_refund})
            returned = self.env['stock.picking'].browse(wizard._create_returns()[0])
            returned.move_ids.write({'quantity': 7, 'picked': True})
            returned._action_done()
            with self.subTest(to_refund=to_refund):
                self.assertEqual(line._dnw_get_received_before(), expected)
                self.assertAlmostEqual(line.qty_received * 12, expected, delta=0.13)

    def test_tol_07_units(self):
        tonne = self.env.ref('uom.product_uom_ton')
        # (product unit, order unit, ordered): the order is 1,000 kg in both cases
        for product_uom, order_uom, ordered in ((self.kg, tonne, 1), (tonne, self.kg, 1000)):
            product = self._product(
                'DNW Steel', rule=self._rule(over=0, action='block'), uom_id=product_uom.id)
            for kilos, expected in ((995, 'done'), (994, 'stock.backorder.confirmation'),
                                    (1001, 'blocked')):
                with self.subTest(order_uom=order_uom.name, kilos=kilos):
                    order = self.env['purchase.order'].create({
                        'partner_id': self.vendor.id,
                        'order_line': [Command.create({
                            'product_id': product.id, 'product_qty': ordered,
                            'product_uom': order_uom.id, 'price_unit': 1})]})
                    order.button_confirm()
                    picking = self._receipt(order)
                    move = picking.move_ids
                    # typed in kg in the detailed operations: tonnes only have 2 decimals
                    move.move_line_ids.write({'product_uom_id': self.kg.id, 'quantity': kilos})
                    if expected == 'blocked':
                        with self.assertRaisesRegex(
                                UserError, '1,001.00 kg, but only 1,000.00 kg'):
                            self._validate(picking)
                        continue
                    self.assertEqual(self._validate(picking), expected)
                    if expected == 'done':
                        self.assertIn(
                            'ordered 1,000.00 kg, received 995.00 kg', self._bodies(order))

    def test_tol_09_window_rights(self):
        order, picking = self._filled(self.warn, 1080)
        warning = self._open_warning(picking)
        self.assertEqual(warning.create_uid, self.worker)
        with self.assertRaises(AccessError):
            warning.create({'reason': 'x'})
        with self.assertRaises(AccessError):
            warning.line_ids.create({'warning_id': warning.id})
        with self.assertRaises(AccessError):
            warning.line_ids.write({'unordered': True})
        for values in ({'picking_ids': [Command.clear()]}, {'line_ids': [Command.clear()]}):
            with self.subTest(values), self.assertRaises(AccessError):
                warning.write(values)
        warning.reason = 'allowed'

    def test_tol_09_warn_needs_a_window(self):
        order, picking = self._filled(self.warn, 1080)
        for marker in (True, 1, 'x'):
            with self.subTest(marker=marker):
                self.assertEqual(self._validate(picking, dnw_skip_tolerance=marker), WINDOW)
        other_order, other = self._filled(self.warn, 1080)
        warning = self._open_warning(other)
        warning.reason = 'for the other receipt'
        self.assertEqual(self._validate(picking, dnw_skip_tolerance=warning.id), WINDOW)

    def test_tol_11_product_added_after_the_window(self):
        listed, later = self._product('DNW Listed'), self._product('DNW Later')
        self.company.dnw_unordered_receipt_action = 'warn'
        order, picking = self._filled(self.warn, 10, ordered=10)
        self._add_move(picking, listed, 3)
        warning = self._open_warning(picking)
        warning.reason = 'sample'
        self._add_move(picking, later, 1)
        warning.action_continue()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(order.order_line.product_id, self.warn)
        self.assertIn('DNW Listed', self._bodies(order))
        self.assertIn('DNW Later', self._bodies(order), 'the history names it too')

    def test_tol_08_purchase_user_without_inventory(self):
        self._skip_with_quality()
        buyer = self._new_user('dnw_buyer_only', 'purchase.group_purchase_user')
        order, picking = self._filled(self.warn, 1080)
        self._continue(picking, buyer)
        self.assertEqual(picking.state, 'done')

    def test_tol_10_one_note_per_document(self):
        products = [self._product(f'DNW {n}', rule=self._rule()) for n in range(3)]
        order = self._order(*[(product, 100) for product in products])
        picking = self._receipt(order)
        picking.move_ids.quantity = 99.9
        before = len(order.message_ids), len(picking.message_ids)
        self.assertEqual(self._validate(picking), 'done')
        for record in (order, picking):
            notes = [m.body for m in record.message_ids
                     if 'closed within tolerance' in m.body]
            self.assertEqual(len(notes), 1, before)
            self.assertEqual(notes[0].count('closed within tolerance'), 3)

    def test_tol_05_menu_and_window_titles(self):
        action = self.env.ref('dnw_purchase_tolerance.dnw_receipt_tolerance_action')
        self.assertEqual(action.name, 'Receipt Tolerances')
        order, picking = self._filled(self.warn, 1080)
        self.assertEqual(
            picking.with_user(self.worker).button_validate()['name'], 'Outside the limits')
