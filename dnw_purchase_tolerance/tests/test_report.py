import random
from collections import defaultdict
from fractions import Fraction
from math import ceil, floor

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from .common import ToleranceCommon

REPORT = 'dnw.receipt.difference'
ACCEPT_FIELDS = ('dnw_accept_reason', 'dnw_accept_user_id', 'dnw_accept_date')


@tagged('post_install', '-at_install')
class TestReport(ToleranceCommon):
    """The Receipt Differences report and the acceptance kept on the receipt."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rule = cls._rule()
        cls.product = cls._product(rule=cls.rule)
        cls.unit = cls.env.ref('uom.product_uom_unit')
        cls.dozen = cls.env.ref('uom.product_uom_dozen')

    def _installed(self, module):
        """Skip the test when an optional app is missing."""
        if not self.env['ir.module.module'].search_count(
                [('name', '=', module), ('state', '=', 'installed')]):
            self.skipTest(f'{module} is not installed')

    def _rows(self, order):
        """The report rows of an order, read from the database."""
        self.env.flush_all()
        self.env.invalidate_all()
        return self.env[REPORT].search([('order_id', 'in', order.ids)], order='id')

    def _finish(self, picking, *quantities):
        """Validate these quantities and cancel what is left."""
        self._fill(picking, *quantities)
        self.assertEqual(self._validate(
            picking, skip_backorder=True, picking_ids_not_to_backorder=picking.ids), 'done')

    def _backorder(self, picking, *quantities):
        """Validate these quantities and keep the rest on a backorder."""
        self._fill(picking, *quantities)
        self.assertEqual(self._validate(picking, skip_backorder=True), 'done')

    def _received(self, quantity, ordered=1000, product=None, **values):
        """An order of one line, received once, nothing more coming."""
        order = self._order((product or self.product, ordered), **values)
        picking = self._receipt(order)
        self._fill(picking, quantity)
        result = self._validate(picking, user=self.permitted)
        if result == 'dnw.stock.tolerance.warning':
            self._continue(picking, user=self.permitted)
        elif result == 'stock.backorder.confirmation':
            self.assertEqual(self._validate(
                picking, skip_backorder=True, picking_ids_not_to_backorder=picking.ids), 'done')
        return order

    def _return(self, picking, quantity, refund=True):
        """Return part of a receipt to the vendor."""
        wizard = self.env['stock.return.picking'].with_context(
            active_id=picking.id, active_model='stock.picking').create({})
        wizard.product_return_moves.write({'quantity': quantity, 'to_refund': refund})
        returned = self.env['stock.picking'].browse(wizard._create_returns()[0])
        returned.move_ids.write({'quantity': quantity, 'picked': True})
        returned._action_done()
        return returned

    def _order_in(self, product, quantity, uom, **values):
        """A confirmed order of one line in another unit."""
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({
                'product_id': product.id, 'product_qty': quantity, 'product_uom': uom.id,
                'price_unit': 12, **values})]})
        order.button_confirm()
        return order

    def assertRow(self, row, **expected):
        """Compare some fields of one row."""
        self.assertEqual(len(row), 1)
        found = {name: row[name] for name in expected}
        for name, value in expected.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                self.assertAlmostEqual(found[name], value, 6, name)
            else:
                self.assertEqual(found[name], value, name)

    # results and limits

    def test_rep_results_and_limit_edges(self):
        cases = [
            # received, result, limit status, value over, value short
            (1000, 'exact', 'within', 0, 0),
            (1050, 'over', 'within', 50, 0),
            (1050.01, 'over', 'outside', 50.01, 0),
            (998, 'short', 'within', 0, 2),
            (995, 'short', 'within', 0, 5),
            (994.99, 'short', 'outside', 0, 5.01),
        ]
        for quantity, result, status, over, short in cases:
            with self.subTest(quantity):
                row = self._rows(self._received(quantity))
                self.assertRow(
                    row, ordered=1000, received=quantity, difference=quantity - 1000,
                    result=result, limit_status=status, value_over=over, value_short=short,
                    over_percent=5, under_percent=0.5,
                    difference_percent=round((quantity - 1000) / 10, 2))
                self.assertEqual(row.partner_id, self.vendor)
                self.assertEqual(row.product_id, self.product)
                self.assertEqual(row.categ_id, self.product.categ_id)
                self.assertEqual(row.uom_id, self.kg)
                self.assertEqual(row.user_id, row.order_id.user_id)
                self.assertTrue(row.date_received)

    def test_rep_line_without_limits(self):
        order = self._received(1100)
        # as a line saved before the module was installed
        order.order_line.sudo().write({
            'dnw_tolerance_set': False, 'dnw_tolerance_over': 0, 'dnw_tolerance_under': 0})
        self.assertRow(
            self._rows(order), result='over', limit_status='no_limits', value_over=100)

    def test_rep_price_discount_and_currency(self):
        currency = self.env['res.currency'].with_context(active_test=False).search(
            [('id', '!=', self.company.currency_id.id)], limit=1)
        currency.active = True
        self.env['res.currency.rate'].search([('currency_id', '=', currency.id)]).unlink()
        self.env['res.currency.rate'].create({
            'name': '2020-01-01', 'rate': 1, 'currency_id': self.company.currency_id.id,
            'company_id': self.company.id})
        self.env['res.currency.rate'].create({
            'name': '2020-01-02', 'rate': 4, 'currency_id': currency.id,
            'company_id': self.company.id})
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id, 'currency_id': currency.id,
            'order_line': [Command.create({
                'product_id': self.product.id, 'product_qty': 10, 'price_unit': 100,
                'discount': 20})]})
        order.button_confirm()
        self._finish(self._receipt(order), 7)
        row = self._rows(order)
        # 3 short at 80 after discount, in the order currency
        self.assertRow(row, result='short', value_short=self.company.currency_id.round(
            240 / order.currency_rate))
        self.assertNotEqual(order.currency_rate, 1)
        self.assertEqual(row.currency_id, self.company.currency_id)

    # units

    def test_rep_dozen_order_piece_receipts(self):
        product = self._product('DNW Screw', uom_id=self.unit.id)
        order = self._order_in(product, 5, self.dozen)
        self._backorder(self._receipt(order), 25)
        self._finish(self._receipt(order), 25)
        # Odoo itself keeps 4.17 dozen, which is 50.04 pieces
        self.assertRow(
            self._rows(order), ordered=60, received=50, difference=-10, result='short',
            value_short=10, uom_id=self.unit)

    def test_rep_tonne_order_kg_product(self):
        order = self._order_in(self.product, 1, self.env.ref('uom.product_uom_ton'))
        self._finish(self._receipt(order), 998)
        self.assertRow(
            self._rows(order), ordered=1000, received=998, difference=-2, result='short',
            value_short=0.02)

    def test_rep_return_in_other_unit(self):
        product = self._product('DNW Screw', uom_id=self.unit.id)
        for refund, received in ((True, 43), (False, 50)):
            with self.subTest(refund=refund):
                order = self._order_in(product, 5, self.dozen)
                picking = self._receipt(order)
                self._finish(picking, 50)
                self._return(picking, 7, refund)
                self.assertRow(self._rows(order), received=received, result='short')

    def test_rep_return_and_receive_again(self):
        order = self._received(1000)
        picking = order.picking_ids
        returned = self._return(picking, 4)
        self.assertRow(self._rows(order), received=996, result='short', limit_status='within')
        self._return(returned, 4)
        self.assertRow(self._rows(order), received=1000, result='exact')

    # receipts

    def test_rep_backorder_open_then_over(self):
        order = self._order((self.product, 100))
        self.assertFalse(self._rows(order), 'nothing received yet')
        self._backorder(self._receipt(order), 60)
        self.assertRow(
            self._rows(order), received=60, difference=-40, result='open', limit_status=False,
            value_short=0, value_over=0)
        self._fill(self._receipt(order), 50)
        self._continue(self._receipt(order), user=self.permitted)
        self.assertRow(
            self._rows(order), received=110, result='over', limit_status='outside',
            value_over=10)

    def test_rep_line_that_never_came(self):
        other = self._product('DNW Bar', rule=self.rule)
        order = self._order((self.product, 100), (other, 100))
        self._backorder(self._receipt(order), 100, 0)
        first, second = self._rows(order)
        self.assertRow(second, received=0, result='open')
        self.assertEqual(second.date_received, first.date_received)
        self._receipt(order).action_cancel()
        first, second = self._rows(order)
        self.assertRow(first, result='exact')
        self.assertRow(second, received=0, result='short', limit_status='outside', value_short=100)

    def test_rep_cancelled_order_is_hidden(self):
        order = self._received(998)
        order.write({'state': 'cancel'})
        self.assertFalse(self._rows(order))

    def test_rep_unordered_product(self):
        extra = self._product('DNW Extra', standard_price=3)
        order = self._order((self.product, 10))
        picking = self._receipt(order)
        self._fill(picking, 10)
        self._add_move(picking, extra, 7)
        # plain Odoo adds the line to the order, which needs purchase rights
        self.assertEqual(self._validate(picking, user=self.env.user), 'done')
        self.assertEqual(order.order_line.product_id, self.product)
        self.assertRow(self._rows(order), product_id=self.product, result='exact')

    def test_rep_order_line_without_quantity(self):
        extra = self._product('DNW Extra')
        order = self._order((self.product, 10))
        picking = self._receipt(order)
        self._fill(picking, 10)
        # a buyer adds the line with no ordered quantity, then it arrives
        line = self.env['purchase.order.line'].create({
            'order_id': order.id, 'product_id': extra.id, 'product_qty': 0, 'price_unit': 3})
        move = self._add_move(picking, extra, 7)
        move.purchase_line_id = line
        self.assertEqual(self._validate(picking, user=self.env.user), 'done')
        row = self._rows(order).filtered(lambda r: r.product_id == extra)
        self.assertRow(
            row, ordered=0, received=7, difference=7, result='unordered',
            limit_status='no_limits', difference_percent=0, value_over=21)

    # other flows

    def test_rep_kit(self):
        self._installed('mrp')
        kit = self._product('DNW Kit', rule=self.rule)
        first, second = self._product('DNW A'), self._product('DNW B')
        self.env['mrp.bom'].create({
            'product_tmpl_id': kit.product_tmpl_id.id, 'type': 'phantom', 'product_qty': 1,
            'product_uom_id': self.kg.id,
            'bom_line_ids': [Command.create({'product_id': first.id, 'product_qty': 2}),
                             Command.create({'product_id': second.id, 'product_qty': 1})]})
        order = self._order((kit, 10))
        picking = self._receipt(order)
        for move in picking.move_ids:
            move.quantity = 14 if move.product_id == first else 7
        self.assertEqual(self._validate(picking, skip_backorder=True), 'done')
        self.assertRow(self._rows(order), ordered=10, received=7, result='open')
        rest = self._receipt(order)
        for move in rest.move_ids:
            move.quantity = move.product_uom_qty
        self.assertEqual(self._validate(rest), 'done')
        self.assertRow(self._rows(order), received=10, result='exact')

    def test_rep_dropship(self):
        self._installed('stock_dropshipping')
        picking_type = self.env['stock.picking.type'].search(
            [('code', '=', 'dropship'), ('company_id', '=', self.company.id)], limit=1)
        customer = self.env['res.partner'].create({'name': 'DNW Customer'})
        order = self._order(
            (self.product, 1000), picking_type_id=picking_type.id, dest_address_id=customer.id)
        picking = self._receipt(order)
        self._finish(picking, 900)
        self.assertRow(self._rows(order), received=900, result='short', limit_status='outside')
        # returned to the vendor
        returned = self._return(picking, 100)
        self.assertEqual(returned.location_dest_id.usage, 'supplier')
        self.assertRow(self._rows(order), received=800)

    def test_rep_subcontracting(self):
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
        self._fill(picking, 998)
        # within tolerance, so the line closes by itself
        self.assertEqual(self._validate(picking), 'done')
        self.assertRow(self._rows(order), received=998, result='short', limit_status='within')
        self.assertEqual(order.order_line.qty_received, 998)

    # companies, rights and views

    def test_rep_companies_and_rights(self):
        other = self.env['res.company'].create({'name': 'DNW Other Company'})
        self.env.user.write({'company_ids': [Command.link(other.id)]})
        mine = self._received(998)
        product = self._product('DNW Other Product')
        theirs = self.env['purchase.order'].with_company(other).create({
            'partner_id': self.vendor.id, 'company_id': other.id,
            'order_line': [Command.create(
                {'product_id': product.id, 'product_qty': 5, 'price_unit': 1})]})
        theirs.button_confirm()
        receipt = self._receipt(theirs)
        receipt.move_ids.write({'quantity': 5, 'picked': True})
        receipt._action_done()
        buyer = self._new_user('dnw_buyer', 'purchase.group_purchase_user')
        self.env.flush_all()
        report = self.env[REPORT].with_user(buyer)
        found = report.search([('order_id', 'in', (mine | theirs).ids)])
        self.assertEqual(found.order_id, mine)
        self.assertRow(self._rows(theirs), result='exact', currency_id=other.currency_id)
        row = report.search([('order_id', '=', mine.id)])
        self.assertEqual(row.action_open_order()['res_id'], mine.id)
        for call in (lambda: row.write({'ordered': 1}), lambda: report.create({}), row.unlink):
            with self.assertRaises(AccessError):
                call()
        with self.assertRaises(AccessError):
            self.env[REPORT].with_user(self.worker).search([])

    def test_rep_views_and_groups(self):
        order = self._received(998)
        self.env.flush_all()
        report = self.env[REPORT]
        for kind in ('pivot', 'tree', 'search'):
            self.assertIn('field', report.get_view(view_type=kind)['arch'])
        groups = report._read_group(
            [('order_id', '=', order.id)], ['partner_id', 'result', 'date_received:month'],
            ['__count', 'value_short:sum', 'difference_percent:avg'])
        self.assertEqual(groups[0][:2], (self.vendor, 'short'))
        self.assertEqual(groups[0][3], 1)
        self.assertEqual(groups[0][4], 2)
        for field in ('categ_id', 'user_id', 'product_id'):
            self.assertTrue(report._read_group([], [field], ['value_over:sum']))
        action = self.env.ref('dnw_purchase_tolerance.dnw_receipt_difference_action')
        self.assertIn('search_default_differences', action.context)
        menu = self.env.ref('dnw_purchase_tolerance.dnw_receipt_difference_menu')
        self.assertEqual(menu.parent_id, self.env.ref('purchase.purchase_report_main'))

    # who accepted

    def _accepted(self, picking):
        """The saved acceptance of a receipt."""
        return (picking.dnw_accept_reason, picking.dnw_accept_user_id,
                bool(picking.dnw_accept_date))

    def test_rep_accept_warn(self):
        order = self._order((self.product, 100))
        picking = self._receipt(order)
        self._fill(picking, 200)
        warning = self._open_warning(picking)
        nobody = (False, self.env['res.users'], False)
        self.assertEqual(self._accepted(picking), nobody, 'go back sets nothing')
        warning.reason = '  Full pallet  '
        warning.action_continue()
        self.assertEqual(self._accepted(picking), ('Full pallet', self.worker, True))
        domain = safe_eval(self.env.ref('dnw_stock_tolerance.dnw_accepted_action').domain)
        self.assertEqual(self.env['stock.picking'].search(domain + [('id', '=', picking.id)]), picking)

    def test_rep_accept_block_with_permission(self):
        product = self._product(rule=self._rule(action='block'))
        order = self._order((product, 100))
        picking = self._receipt(order)
        self._fill(picking, 200)
        with self.assertRaises(UserError):
            self._validate(picking)
        self.assertFalse(picking.dnw_accept_date)
        self._continue(picking, user=self.permitted, reason='Agreed')
        self.assertEqual(self._accepted(picking), ('Agreed', self.permitted, True))

    def test_rep_accept_not_for_normal_receipts(self):
        picking = self._received(998).picking_ids
        self.assertFalse(picking.dnw_accept_date)

    def test_rep_accept_two_receipts_together(self):
        first, second, third = (self._receipt(self._order((self.product, 100))) for i in range(3))
        self._fill(first, 200)
        self._fill(second, 200)
        self._fill(third, 100)
        self._continue(first | second | third, reason='Both')
        self.assertEqual((first | second).mapped('dnw_accept_reason'), ['Both', 'Both'])
        self.assertFalse(third.dnw_accept_date)

    def test_rep_accept_backorder_and_copy(self):
        other = self._product('DNW Bar', rule=self.rule)
        order = self._order((self.product, 100), (other, 100))
        picking = self._receipt(order)
        self._fill(picking, 200, 40)
        action = self._continue(picking)
        self.assertEqual(action['res_model'], 'stock.backorder.confirmation')
        self.env[action['res_model']].with_user(self.worker).with_context(
            action['context']).create({}).process()
        backorder = self._receipt(order)
        self.assertTrue(backorder)
        self.assertTrue(picking.dnw_accept_date)
        for record in (backorder, picking.copy()):
            self.assertEqual([record[name] for name in ACCEPT_FIELDS if record[name]], [])

    def test_rep_accept_fields_closed_to_users(self):
        picking = self._receipt(self._order((self.product, 100)))
        manager = self._new_user('dnw_manager', 'stock.group_stock_manager')
        values = {
            'dnw_accept_reason': 'x', 'dnw_accept_user_id': self.worker.id,
            'dnw_accept_date': '2020-01-01 00:00:00'}
        create_values = {
            'picking_type_id': picking.picking_type_id.id,
            'location_id': picking.location_id.id,
            'location_dest_id': picking.location_dest_id.id}
        for user in (self.worker, manager):
            for name, value in values.items():
                with self.subTest(user=user.login, field=name):
                    with self.assertRaises(UserError):
                        picking.with_user(user).write({name: value})
                    with self.assertRaises(UserError), self.env.cr.savepoint():
                        self.env['stock.picking'].with_user(user).create(
                            {**create_values, name: value})
                    with self.assertRaises(UserError), self.env.cr.savepoint():
                        self.env['stock.picking'].with_user(user).with_context(
                            **{f'default_{name}': value}).create(create_values)

    # random

    def test_rep_random_against_python(self):
        """Random orders, receipts and returns: every row equals a count of its own."""
        rng = random.Random(20261225)
        ton = self.env.ref('uom.product_uom_ton')
        screw = self._product('DNW Screw', uom_id=self.unit.id)
        # order unit, product, size of the order unit and the smaller unit, in product units
        kinds = [
            (self.kg, self.product, 1, 1), (ton, self.product, 1000, 1),
            (self.dozen, screw, 12, 1), (self.unit, screw, 1, 1)]
        seen = defaultdict(int)
        for case in range(40):
            uom, product, size, small = rng.choice(kinds)
            ordered = rng.randint(1, 3) if size == 1000 else rng.randint(1, 20)
            price = rng.randint(1, 9)
            over, under = rng.choice([(0, 0), (5, 10), (10, 25), (50, 50)])
            has_limits = rng.random() < 0.8
            product.dnw_receipt_tolerance_id = self._rule(
                over, under, 'allow') if has_limits else False
            order = self._order_in(product, ordered, uom, price_unit=price)
            total = ordered * size
            received = 0
            waiting = False
            for step in range(rng.randint(1, 3)):
                picking = self._receipt(order)
                if not picking:
                    break
                quantity = rng.choice([total, total // 2, total // 3 + 1, rng.randint(1, total * 2)])
                quantity = max(quantity, 1)
                self._fill(picking, quantity)
                keep = rng.random() < 0.5
                context = {'skip_backorder': True}
                if not keep:
                    context['picking_ids_not_to_backorder'] = picking.ids
                self.assertEqual(self._validate(picking, **context), 'done')
                received += quantity
                # the module closes a small shortage whatever is chosen
                waiting = bool(self._receipt(order))
                if rng.random() < 0.3:
                    back = rng.randint(1, quantity)
                    refund = rng.random() < 0.7
                    self._return(picking, back, refund)
                    received -= back if refund else 0
                    seen['return'] += 1
            difference = Fraction(received - total)
            if difference > 0:
                result = 'over'
            elif not difference:
                result = 'exact'
            else:
                result = 'open' if waiting else 'short'
            most = floor(Fraction(total * (100 + over), 100 * small) * 100)
            least = ceil(Fraction(total * (100 - under), 100 * small) * 100)
            if not has_limits:
                status = 'no_limits'
            elif result == 'open':
                status = False
            else:
                status = 'within' if least <= received * 100 <= most else 'outside'
            # the order price is per order unit
            value = float(round(difference * price / size, 2))
            with self.subTest(case=case, unit=uom.name, ordered=ordered, received=received):
                self.assertRow(
                    self._rows(order), ordered=total, received=received,
                    difference=float(difference), result=result, limit_status=status,
                    value_over=value if result == 'over' else 0,
                    value_short=-value if result == 'short' else 0)
            seen[result] += 1
            seen[status] += 1
        for name in ('over', 'short', 'exact', 'open', 'within', 'outside', 'no_limits', 'return'):
            self.assertGreater(seen[name], 0, name)
