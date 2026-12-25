"""Quality assurance: negative and edge cases. Test names carry the case id of test-plan.md."""
import time

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import Form, tagged

from .common import ToleranceCommon

WINDOW = 'dnw.stock.tolerance.warning'
BACKORDER = 'stock.backorder.confirmation'


@tagged('post_install', '-at_install')
class TestNegative(ToleranceCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warn = cls._product('QA Warn', rule=cls._rule())
        cls.block = cls._product('QA Block', rule=cls._rule(action='block'))

    def _installed(self, module):
        """Skip the test when an optional app is missing."""
        if not self.env['ir.module.module'].search_count(
                [('name', '=', module), ('state', '=', 'installed')]):
            self.skipTest(f'{module} is not installed')

    def _filled(self, product, quantity, ordered=1000):
        order = self._order((product, ordered))
        picking = self._receipt(order)
        self._fill(picking, quantity)
        return order, picking

    def _wizard(self, action, user=None):
        """The record of a window returned by button_validate."""
        return self.env[action['res_model']].with_user(user or self.worker).with_context(
            action['context'])

    def _count(self, record, text):
        return sum(text in (body or '') for body in record.message_ids.mapped('body'))

    # windows after each other

    def test_qa_tol_101_warn_then_no_backorder(self):
        other = self._product('QA Bar')
        closed = self._product('QA Close', rule=self._rule())
        order = self._order((self.warn, 1000), (other, 10), (closed, 1000))
        picking = self._receipt(order)
        self._fill(picking, 1080, 5, 998)
        action = self._continue(picking)
        self.assertEqual(action['res_model'], BACKORDER)
        self._wizard(action).create({}).process_cancel_backorder()
        self.assertEqual(picking.state, 'done')
        self.assertEqual(order.picking_ids, picking)
        self.assertEqual(self._count(order, 'outside the limits'), 1)
        self.assertEqual(self._count(order, 'closed within tolerance'), 1)

    def test_qa_tol_102_batch_with_two_warnings(self):
        self._installed('stock_picking_batch')
        first, one = self._filled(self.warn, 1080)
        second, two = self._filled(self.warn, 1090)
        batch = self.env['stock.picking.batch'].create(
            {'picking_type_id': one.picking_type_id.id})
        (one | two).batch_id = batch
        batch.action_confirm()
        action = batch.with_user(self.worker).action_done()
        self.assertEqual(action['res_model'], WINDOW)
        warning = self._wizard(action).browse(action['res_id'])
        self.assertEqual(len(warning.line_ids), 2)
        warning.reason = 'two coils'
        warning.action_continue()
        self.assertEqual((one | two).mapped('state'), ['done', 'done'])
        self.assertEqual(batch.state, 'done')
        self.assertEqual(self._count(one, 'outside the limits'), 1)
        self.assertNotIn('1,090.00', self._bodies(one))

    # lots, serials, expiry, putaway

    def _lines(self, move, *pairs):
        """Replace the detailed operations of a move by (lot name, quantity) pairs."""
        move.move_line_ids.unlink()
        move.move_line_ids = [Command.create({
            'lot_name': lot, 'quantity': qty, 'product_id': move.product_id.id,
            'uom_id': move.uom_id.id, 'picking_id': move.picking_id.id,
            'location_id': move.location_id.id,
            'location_dest_id': move.location_dest_id.id}) for lot, qty in pairs]

    def test_qa_tol_103_serial_numbers(self):
        unit = self.env.ref('uom.product_uom_unit')
        product = self._product(
            'QA Serial', rule=self._rule(under=20, action='block'),
            tracking='serial', uom_id=unit.id)
        order = self._order((product, 10))
        picking = self._receipt(order)
        self._lines(picking.move_ids, *[(f'QA-SN-{n}', 1) for n in range(9)])
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)
        self.assertEqual(order.order_line.qty_received, 9)

    def test_qa_tol_104_two_lots(self):
        product = self._product('QA Lot', rule=self._rule(action='block'), tracking='lot')
        order = self._order((product, 1000))
        picking = self._receipt(order)
        self._lines(picking.move_ids, ('QA-L1', 600), ('QA-L2', 480))
        with self.assertRaises(UserError):
            self._validate(picking)
        self._lines(picking.move_ids, ('QA-L1', 600), ('QA-L2', 398))
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)

    def test_qa_tol_105_expired_lot_after_warning(self):
        self._installed('product_expiry')
        product = self._product(
            'QA Expiry', rule=self._rule(), tracking='lot', use_expiration_date=True)
        order = self._order((product, 100))
        picking = self._receipt(order)
        self._lines(picking.move_ids, ('QA-EXP', 120))
        picking.move_ids.move_line_ids.expiration_date = '2000-01-01'
        action = picking.with_user(self.worker).button_validate()
        seen = []
        for _step in range(4):
            if not isinstance(action, dict):
                break
            seen.append(action['res_model'])
            if action['res_model'] == WINDOW:
                warning = self._wizard(action).browse(action['res_id'])
                warning.reason = 'ok'
                action = warning.action_continue()
            else:
                self.assertEqual(action['res_model'], 'expiry.picking.confirmation')
                record = self._wizard(action)
                record = record.browse(action['res_id']) if action.get('res_id') else record.create({})
                action = record.process()
        self.assertEqual(picking.state, 'done', seen)
        self.assertEqual(seen.count(WINDOW), 1, seen)

    def test_qa_tol_106_putaway(self):
        shelf = self.env['stock.location'].create({
            'name': 'QA Shelf', 'location_id': self.warehouse.lot_stock_id.id})
        self.env['stock.putaway.rule'].create({
            'product_id': self.block.id, 'location_in_id': self.warehouse.lot_stock_id.id,
            'location_out_id': shelf.id})
        order, picking = self._filled(self.block, 998)
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(order.picking_ids, picking)
        self.assertEqual(
            self.env['stock.quant']._get_available_quantity(self.block, shelf), 998)

    # returns, changed orders, several receipts

    def _return(self, picking, quantity, refund=True):
        returned = picking._create_return()
        returned.move_ids.write({'product_uom_qty': quantity, 'to_refund': refund})
        returned.action_confirm()
        returned.move_ids.quantity = quantity
        self.assertEqual(self._validate(returned), 'done')
        return returned

    def test_qa_tol_107_return_and_receive_again(self):
        order, picking = self._filled(self.block, 1000)
        self.assertEqual(self._validate(picking), 'done')
        returned = self._return(picking, 100)
        returned = returned._create_return()
        returned.move_ids.product_uom_qty = 151
        returned.action_confirm()
        again = returned
        again.move_ids.quantity = 151
        with self.assertRaises(UserError):
            self._validate(again)
        again.move_ids.quantity = 100
        self.assertEqual(self._validate(again, skip_backorder=True), 'done')
        self.assertEqual(order.order_line.qty_received, 1000)

    def test_qa_tol_108_quantity_changed_after_approval(self):
        order = self._order((self.block, 1000))
        picking = self._receipt(order)
        order.order_line.product_qty = 900
        self._fill(picking, 946)
        with self.assertRaisesRegex(UserError, '945.00 kg'):
            self._validate(picking)
        order.order_line.product_qty = 1100
        self._fill(picking, 1155)
        self.assertEqual(self._validate(picking), 'done')

    def test_qa_tol_109_split_note_is_true(self):
        """With 2 kg still open on a second receipt, nothing may say that no more is coming."""
        order, picking = self._filled(self.block, 998)
        picking.move_ids.picked = True
        picking.action_split_transfer()
        open_receipt = order.picking_ids - picking
        self.assertEqual(open_receipt.move_ids.product_uom_qty, 2)
        self.assertEqual(self._validate(picking), 'done')
        self.assertEqual(open_receipt.state, 'assigned')
        self.assertNotIn(
            'No backorder for the missing', self._bodies(order),
            'the receipt for the missing 2 kg is still open')

    def test_qa_tol_110_two_lines_of_one_product(self):
        product = self._product('QA Twice', rule=self._rule(action='block'))
        order = self._order((product, 1000))
        product.dnw_receipt_tolerance_id = self._rule(over=20, action='block')
        order.order_line = [Command.create(
            {'product_id': product.id, 'product_qty': 1000, 'price_unit': 2})]
        self.assertEqual(order.order_line.mapped('dnw_tolerance_over'), [5, 20])
        picking = self._receipt(order)
        self.assertEqual(len(picking.move_ids), 2)
        self._fill(picking, 1051, 1200)
        with self.assertRaisesRegex(UserError, '1,051.00 kg'):
            self._validate(picking)
        self._fill(picking, 1050, 1200)
        self.assertEqual(self._validate(picking), 'done')

    def test_qa_tol_111_order_cancelled(self):
        order, picking = self._filled(self.block, 1080)
        order.button_cancel()
        self.assertEqual(picking.state, 'cancel')

    def test_qa_tol_112_delete_rule_in_use(self):
        rules = [self._rule(over=over) for over in (1, 2, 3, 4)]
        category = self.env['product.category'].create({'name': 'QA Category'})
        vendor = self.env['res.partner'].create({'name': 'QA Vendor'})
        product = self._product('QA Used', categ_id=category.id, rule=rules[0])
        category.dnw_receipt_tolerance_id = rules[1]
        vendor.dnw_receipt_tolerance_id = rules[2]
        self.company.dnw_receipt_tolerance_id = rules[3]
        for rule in rules:
            rule.unlink()
        self.env.flush_all()
        self.env.invalidate_all()
        for record in (product, category, vendor, self.company):
            self.assertFalse(record.dnw_receipt_tolerance_id, record._name)
            record.web_read({'dnw_receipt_tolerance_id': {'fields': {'display_name': {}}}})
        order = self._order((product, 10), vendor=vendor)
        self.assertFalse(order.order_line.dnw_tolerance_set)

    # the window and the marker

    def test_qa_tol_113_window_cannot_be_borrowed(self):
        order, picking = self._filled(self.block, 1080)
        other_order, other_picking = self._filled(self.block, 1080)
        picking.move_ids.picked = other_picking.move_ids.picked = True
        warning = self._open_warning(picking, self.permitted)
        warning.reason = 'mine'
        self.env.flush_all()
        for marker in (warning.id + 1000, -1, True, str(warning.id), float(warning.id),
                       [warning.id]):
            with self.subTest(marker=marker), self.assertRaises(UserError):
                picking.move_ids.with_user(self.permitted).with_context(
                    dnw_skip_tolerance=marker)._action_done()
        with self.assertRaises(UserError):
            other_picking.with_user(self.permitted).with_context(
                dnw_skip_tolerance=warning.id)._action_done()
        with self.assertRaises(UserError):
            picking.with_user(self.worker).with_context(
                dnw_skip_tolerance=warning.id).button_validate()
        for reason in ('', '   \n ', False):
            warning.reason = reason
            with self.assertRaisesRegex(UserError, 'Please give a reason.'):
                warning.action_continue()
        self.assertEqual(picking.state, 'assigned')

    def test_qa_tol_114_window_of_another_user_is_useless(self):
        order, picking = self._filled(self.warn, 1080)
        warning = self._open_warning(picking)
        warning.reason = 'mine'
        self.env.flush_all()
        self.env.invalidate_all()
        # Odoo lets another warehouse user write on the window, but it stays of no use to him
        warning.with_user(self.permitted).write({'reason': 'changed'})
        picking.move_ids.picked = True
        self.assertFalse(picking.move_ids.with_user(self.permitted).with_context(
            dnw_skip_tolerance=warning.id)._dnw_get_warning())

    def test_qa_tol_115_purchase_user_can_pass_a_warning(self):
        """TOL-08: everyone who can validate may continue."""
        self._skip_without_inventory_rights()
        buyer = self._new_user('qa_buyer_only', 'purchase.group_purchase_user')
        # plain Odoo lets this user validate a receipt
        order, picking = self._filled(self.warn, 1000)
        self.assertEqual(self._validate(picking, buyer), 'done')
        order, picking = self._filled(self.warn, 1080)
        action = picking.with_user(buyer).button_validate()
        self.assertEqual(action['res_model'], WINDOW)
        warning = self._wizard(action, buyer).browse(action['res_id'])
        warning.reason = 'buyer accepts'
        warning.action_continue()
        self.assertEqual(picking.state, 'done')

    def test_qa_tol_116_own_window_gives_no_extra_rights(self):
        """A window made by RPC must not let a warehouse user add order lines when nothing is wrong."""
        extra = self._product('QA Extra')
        order, picking = self._filled(self.warn, 10, ordered=10)
        self._add_move(picking, extra, 3)
        picking.move_ids.picked = True
        with self.assertRaises(AccessError):
            self.env[WINDOW].with_user(self.worker).create(
                {'picking_ids': picking.ids, 'reason': 'forged'})

    def test_qa_tol_131_marker_does_not_skip_the_warning(self):
        """A made-up marker still leads to the warning window."""
        order, picking = self._filled(self.warn, 1080)
        picking.move_ids.picked = True
        for marker in (True, 1, -1, '1'):
            with self.subTest(marker=marker):
                action = picking.with_user(self.worker).with_context(
                    dnw_skip_tolerance=marker).button_validate()
                self.assertEqual(action['res_model'], WINDOW)
                self.assertEqual(picking.state, 'assigned')

    def test_qa_tol_117_reason_is_escaped(self):
        order, picking = self._filled(self.warn, 1080)
        self._continue(picking, reason='<img src=x onerror=alert(1)>')
        self.assertNotIn('<img', self._bodies(order))
        self.assertIn('&lt;img', self._bodies(order))

    # saved limits

    def test_qa_tol_118_saved_limits_by_context_and_import(self):
        buyer = self._new_user(
            'qa_buyer', 'purchase.group_purchase_manager', 'stock.group_stock_user')
        order = self._order((self.block, 1000))
        line = order.order_line
        result = self.env['purchase.order.line'].with_user(buyer).load(
            ['.id', 'dnw_tolerance_action'], [[str(line.id), 'Allow']])
        self.assertFalse(result['ids'], result)
        self.env['purchase.order'].with_user(buyer).browse(order.id).with_context(
            default_dnw_tolerance_action='allow', default_dnw_tolerance_over=900).write({
                'order_line': [Command.create(
                    {'product_id': self.block.id, 'product_qty': 1, 'price_unit': 3})]})
        self.assertEqual(order.order_line.mapped('dnw_tolerance_over'), [5, 5])
        self.assertEqual(order.order_line.mapped('dnw_tolerance_action'), ['block', 'block'])

    # companies and roles

    def test_qa_tol_119_user_of_company_b(self):
        company = self.env['res.company'].create({'name': 'QA Company B'})
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
        worker = self._new_user('qa_worker_b', 'stock.group_stock_user')
        worker.write({'company_ids': [Command.set(company.ids)], 'company_id': company.id})
        rule = self._rule(action='block', company_id=company.id)
        company.dnw_receipt_tolerance_id = rule
        self.env.user.company_ids |= company
        order = self.env['purchase.order'].with_company(company).create({
            'partner_id': self.vendor.id, 'company_id': company.id,
            'picking_type_id': warehouse.in_type_id.id,
            'order_line': [Command.create({'product_id': self.warn.id, 'product_qty': 1000})]})
        order.button_confirm()
        self.assertEqual(order.order_line.dnw_tolerance_action, 'block')
        picking = self._receipt(order)
        picking.move_ids.quantity = 1080
        self.env.flush_all()
        self.env.invalidate_all()
        with self.assertRaises(UserError):
            picking.with_user(worker).with_context(
                allowed_company_ids=company.ids).button_validate()
        picking.move_ids.quantity = 998
        self.assertIs(picking.with_user(worker).with_context(
                allowed_company_ids=company.ids).button_validate(), True)
        self.assertEqual(order.picking_ids, picking)

    def test_qa_tol_120_salesperson_opens_forms(self):
        self._installed('sale_management')
        seller = self._new_user('qa_seller', 'sales_team.group_sale_salesman')
        rule = self._rule()
        category = self.env['product.category'].create({'name': 'QA Cat'})
        category.dnw_receipt_tolerance_id = rule
        self.warn.categ_id = category
        self.vendor.dnw_receipt_tolerance_id = rule
        self.env.flush_all()
        self.env.invalidate_all()
        for record in (self.warn.product_tmpl_id, self.warn, category, self.vendor):
            with self.subTest(record._name):
                Form(record.with_user(seller))

    # volume and other flows

    def _big(self, products, quantity):
        order = self._order(*[(product, 100) for product in products])
        picking = self._receipt(order)
        picking.move_ids.quantity = quantity
        self.env.flush_all()
        self.env.invalidate_all()
        queries, start = self.env.cr.sql_log_count, time.time()
        picking.with_user(self.worker).with_context(skip_backorder=True).button_validate()
        self.env.flush_all()
        return order, picking, self.env.cr.sql_log_count - queries, time.time() - start

    def test_qa_tol_121_two_hundred_lines(self):
        rule = self._rule()
        plain = [self._product(f'QA P{n}') for n in range(200)]
        ruled = [self._product(f'QA R{n}', rule=rule) for n in range(200)]
        base = self._big(plain, 100)
        within = self._big(ruled, 100)
        closed = self._big(ruled, 99.9)
        print('QA-PERF plain %s q %.2f s | ruled exact %s q %.2f s | ruled closed %s q %.2f s, '
              '%s notes on the order' % (*base[2:], *within[2:], *closed[2:],
                                         self._count(closed[0], 'closed within tolerance')))
        self.assertEqual(closed[0].picking_ids, closed[1])
        self.assertLess(within[2], base[2] * 1.2, 'queries without anything to close')
        self.assertEqual(self._count(closed[0], 'closed within tolerance'), 1,
                         'one note for the order, not one per line')
        self.assertLess(closed[2], base[2] * 1.25, 'queries with 200 closed lines')

    def test_qa_tol_122_other_operations_unchanged(self):
        stock = self.warehouse.lot_stock_id
        self.company.dnw_receipt_tolerance_id = self._rule(action='block')
        self.company.dnw_unordered_receipt_action = 'block'
        self.env['stock.quant']._update_available_quantity(self.block, stock, 100)
        scrap = self.env['stock.move'].create({
            'product_id': self.block.id, 'product_uom_qty': 5, 'quantity': 5, 'is_scrap': True,
            'location_id': stock.id, 'location_dest_id': self.company.scrap_location_id.id})
        scrap._action_scrap()
        self.assertEqual(scrap.state, 'done')
        quant = self.env['stock.quant']._gather(self.block, stock)
        quant.inventory_quantity = 500
        quant.action_apply_inventory()
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.block, stock), 500)
        customers = self.env.ref('stock.stock_location_customers')
        for kind, source, destination in (
                (self.warehouse.out_type_id, stock, customers),
                (self.warehouse.int_type_id, stock, self.env['stock.location'].create(
                    {'name': 'QA Bin', 'location_id': stock.id}))):
            picking = self.env['stock.picking'].create({
                'picking_type_id': kind.id, 'location_id': source.id,
                'location_dest_id': destination.id,
                'move_ids': [Command.create({
                    'product_id': self.block.id, 'product_uom_qty': 10,
                    'location_id': source.id, 'location_dest_id': destination.id})]})
            picking.action_confirm()
            picking.move_ids.quantity = 20
            self.assertEqual(self._validate(picking), 'done')

    def test_qa_tol_123_tonnes(self):
        """A tolerance still works when the order unit is large."""
        tonne = self.env.ref('uom.product_uom_ton')
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({
                'product_id': self.block.id, 'product_qty': 1, 'uom_id': tonne.id,
                'price_unit': 1})]})
        order.button_confirm()
        picking = self._receipt(order)
        self.assertEqual(picking.move_ids.uom_id, self.kg)
        picking.move_ids.quantity = 997
        self.assertEqual(self._validate(picking), 'done', '0.3% short, 0.5% is allowed')

    def test_qa_tol_124_detailed_line_without_move(self):
        """A barcode scan adds a detailed operation, not a move."""
        self.company.dnw_unordered_receipt_action = 'block'
        extra = self._product('QA Scanned')
        order, picking = self._filled(self.warn, 10, ordered=10)
        self.env['stock.move.line'].create({
            'picking_id': picking.id, 'product_id': extra.id, 'quantity': 2, 'picked': True,
            'uom_id': self.kg.id, 'location_id': picking.location_id.id,
            'location_dest_id': picking.location_dest_id.id})
        picking.move_ids.picked = True
        with self.assertRaisesRegex(UserError, 'QA Scanned'):
            self._validate(picking)

    def test_qa_tol_128_dozens_in_parts(self):
        """Exactly the ordered total, received in two parts, is neither too much nor short."""
        unit = self.env.ref('uom.product_uom_unit')
        dozen = self.env.ref('uom.product_uom_dozen')
        for first in (50, 100):
            with self.subTest(first):
                product = self._product(
                    'QA Dozen', rule=self._rule(over=0, action='block'), uom_id=unit.id)
                order = self.env['purchase.order'].create({
                    'partner_id': self.vendor.id,
                    'order_line': [Command.create({
                        'product_id': product.id, 'product_qty': 10,
                        'uom_id': dozen.id, 'price_unit': 1})]})
                order.button_confirm()
                picking = self._receipt(order)
                picking.move_ids.quantity = first
                self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
                rest = self._receipt(order)
                rest.move_ids.quantity = 120 - first
                self.assertEqual(self._validate(rest), 'done')
                self.assertNotIn('closed within tolerance', self._bodies(order))

    def test_qa_tol_129_warehouse_user_accepts_unordered(self):
        self.company.dnw_unordered_receipt_action = 'warn'
        extra = self._product('QA Sample')
        order, picking = self._filled(self.warn, 1080)
        self._add_move(picking, extra, 3)
        self._continue(picking)
        self.assertEqual(picking.state, 'done')
        line = order.order_line.filtered(lambda x: x.product_id == extra)
        self.assertEqual((line.product_qty, line.qty_received), (0, 3))

    def test_qa_tol_130_purchase_user_dozens_in_parts(self):
        """The count of earlier receipts needs no rights that this user does not have."""
        self._skip_without_inventory_rights()
        buyer = self._new_user('qa_buyer_dozen', 'purchase.group_purchase_user')
        product = self._product(
            'QA Dozen Buyer', rule=self._rule(over=0, action='block'),
            uom_id=self.env.ref('uom.product_uom_unit').id)
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({
                'product_id': product.id, 'product_qty': 10,
                'uom_id': self.env.ref('uom.product_uom_dozen').id, 'price_unit': 1})]})
        order.button_confirm()
        picking = self._receipt(order)
        picking.move_ids.quantity = 50
        self.assertEqual(self._validate(picking, buyer, skip_backorder=True), 'done')
        rest = self._receipt(order)
        rest.move_ids.quantity = 70
        self.assertEqual(self._validate(rest, buyer), 'done')

    # Enterprise Barcode and Quality

    def test_qa_tol_125_barcode_call(self):
        """The context that stock_barcode sends: skip_backorder, then our window."""
        other = self._product('QA Bar')
        order = self._order((self.warn, 1000), (other, 10))
        picking = self._receipt(order)
        self._fill(picking, 1080, 5)
        context = {'display_detailed_backorder': True, 'skip_backorder': True,
                   'barcode_trigger': True}
        action = picking.with_user(self.worker).with_context(**context).button_validate()
        self.assertEqual(action['res_model'], WINDOW)
        warning = self._wizard(action).browse(action['res_id'])
        warning.reason = 'scanned'
        self.assertIs(warning.action_continue(), True)
        self.assertEqual(picking.state, 'done')
        self.assertEqual(self._receipt(order).move_ids.product_uom_qty, 5)

    def test_qa_tol_126_barcode_no_backorder(self):
        other = self._product('QA Bar')
        order = self._order((self.warn, 1000), (other, 10))
        picking = self._receipt(order)
        self._fill(picking, 998, 5)
        self.assertEqual(self._validate(
            picking, skip_backorder=True, picking_ids_not_to_backorder=picking.id,
            barcode_trigger=True), 'done')
        self.assertEqual(order.picking_ids, picking)

    def test_qa_tol_127_quality_check_after_warning(self):
        self._installed('quality_control')
        product = self._product('QA Checked', rule=self._rule())
        self.env['quality.point'].create({
            'picking_type_ids': [Command.link(self.warehouse.in_type_id.id)],
            'product_ids': [Command.link(product.id)]})
        order, picking = self._filled(product, 1080)
        action = picking.with_user(self.worker).button_validate()
        seen = []
        for _step in range(4):
            if not isinstance(action, dict):
                break
            seen.append(action.get('res_model'))
            if action.get('res_model') == WINDOW:
                warning = self._wizard(action).browse(action['res_id'])
                warning.reason = 'ok'
                action = warning.action_continue()
            else:
                picking.check_ids.with_user(self.worker).do_pass()
                action = picking.with_user(self.worker).with_context(
                    action.get('context', {})).button_validate()
        self.assertEqual(picking.state, 'done', seen)
        self.assertEqual(seen.count(WINDOW), 1, seen)
