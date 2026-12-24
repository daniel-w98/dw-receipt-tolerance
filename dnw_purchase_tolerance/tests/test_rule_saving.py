from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import tagged

from .common import ToleranceCommon


@tagged('post_install', '-at_install')
class TestRuleSaving(ToleranceCommon):

    def _saved(self, line):
        return (line.dnw_tolerance_set, line.dnw_tolerance_over,
                line.dnw_tolerance_under, line.dnw_tolerance_action)

    def test_tol_03_order_of_rules(self):
        by_product, by_category, by_vendor, by_company = [
            self._rule(over=over) for over in (1, 2, 3, 4)]
        parent = self.env['product.category'].create({'name': 'DNW Metal'})
        child = self.env['product.category'].create({'name': 'DNW Steel', 'parent_id': parent.id})
        parent.dnw_receipt_tolerance_id = by_category
        self.vendor.dnw_receipt_tolerance_id = by_vendor
        self.company.dnw_receipt_tolerance_id = by_company
        contact = self.env['res.partner'].create({'name': 'DNW Sales', 'parent_id': self.vendor.id})
        second_vendor = self.env['res.partner'].create({'name': 'DNW Vendor 2'})
        cases = (
            (self._product(rule=by_product, categ_id=child.id), self.vendor, 1),
            (self._product(categ_id=child.id), self.vendor, 2),
            (self._product(), contact, 3),
            (self._product(), second_vendor, 4),
        )
        for product, vendor, over in cases:
            with self.subTest(over):
                order = self._order((product, 10), vendor=vendor)
                self.assertEqual(order.order_line.dnw_tolerance_over, over)

    def test_tol_03_archived_and_other_company_skipped(self):
        other = self.env['res.company'].create({'name': 'DNW Other Company'})
        archived = self._rule(over=1)
        foreign = self._rule(over=2, company_id=other.id)
        fallback = self._rule(over=3)
        self.vendor.dnw_receipt_tolerance_id = fallback
        product = self._product(rule=archived)
        archived.active = False
        self.assertEqual(self._order((product, 10)).order_line.dnw_tolerance_over, 3)
        product.dnw_receipt_tolerance_id = foreign
        self.assertEqual(self._order((product, 10)).order_line.dnw_tolerance_over, 3)
        fallback.unlink()
        self.assertEqual(self._saved(self._order((product, 10)).order_line), (False, 0, 0, False))

    def test_tol_04_rule_changes_leave_order_alone(self):
        rule = self._rule(action='block')
        product = self._product(rule=rule)
        order = self._order((product, 1000))
        rule.over_percent = 20
        self.assertEqual(self._saved(order.order_line), (True, 5, 0.5, 'block'))
        order.with_user(self.env.ref('base.user_admin')).button_approve()
        self.assertEqual(order.order_line.dnw_tolerance_over, 5, 'approved orders are not redone')
        rule.unlink()
        self.assertEqual(self._saved(order.order_line), (True, 5, 0.5, 'block'))
        picking = self._receipt(order)
        self._fill(picking, 1080)
        with self.assertRaises(UserError):
            self._validate(picking)

    def test_tol_04_added_line_and_new_product(self):
        product = self._product(rule=self._rule(over=5))
        other = self._product('DNW Other', rule=self._rule(over=7))
        order = self._order((self._product('DNW Plain'), 1))
        self.assertFalse(order.order_line.dnw_tolerance_set)
        order.order_line = [Command.create({'product_id': product.id, 'product_qty': 1})]
        line = order.order_line.filtered(lambda x: x.product_id == product)
        self.assertEqual(line.dnw_tolerance_over, 5)
        draft = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'order_line': [Command.create({'product_id': product.id, 'product_qty': 1})]})
        self.assertFalse(draft.order_line.dnw_tolerance_set, 'saved on approval only')
        draft.order_line.product_id = other
        draft.button_confirm()
        self.assertEqual(draft.order_line.dnw_tolerance_over, 7)
        line = order.order_line.filtered(lambda x: x.product_id != product)
        line.move_ids._action_cancel()
        line.product_id = other
        self.assertEqual(line.dnw_tolerance_over, 7)

    def test_tol_04_reapproval_and_duplicate(self):
        rule = self._rule()
        order = self._order((self._product(rule=rule), 10))
        self.assertFalse(order.copy().order_line.dnw_tolerance_set)
        order.button_cancel()
        order.button_draft()
        rule.over_percent = 9
        order.button_confirm()
        self.assertEqual(order.order_line.dnw_tolerance_over, 9)

    def test_tol_04_users_cannot_set_saved_limits(self):
        buyer = self._new_user('dnw_buyer', 'purchase.group_purchase_manager')
        order = self._order((self._product(), 10))
        for values in ({'dnw_tolerance_over': 50}, {'dnw_tolerance_set': True},
                       {'dnw_tolerance_under': 50}, {'dnw_tolerance_action': 'allow'}):
            with self.subTest(values):
                with self.assertRaisesRegex(UserError, 'cannot be changed by hand'):
                    order.order_line.with_user(buyer).write(values)
                with self.assertRaisesRegex(UserError, 'cannot be changed by hand'):
                    order.with_user(buyer).write({'order_line': [Command.create(
                        {'product_id': order.order_line.product_id.id, **values})]})
        result = self.env['purchase.order.line'].with_user(buyer).load(
            ['order_id/.id', 'product_id/.id', 'product_qty', 'dnw_tolerance_over'],
            [[str(order.id), str(order.order_line.product_id.id), '1', '50']])
        self.assertFalse(result['ids'])

    def test_tol_16_purchase_access(self):
        buyer = self._new_user('dnw_buyer', 'purchase.group_purchase_user')
        boss = self._new_user('dnw_boss', 'purchase.group_purchase_manager')
        rule = self._rule()
        self.assertEqual(rule.with_user(buyer).over_percent, 5)
        with self.assertRaises(AccessError):
            rule.with_user(buyer).over_percent = 6
        rule.with_user(boss).over_percent = 6
        self.env['dnw.stock.tolerance'].with_user(boss).create({'name': 'x'}).unlink()

    def test_tol_17_two_companies(self):
        other = self.env['res.company'].create({'name': 'DNW Second Company'})
        self.env.user.company_ids |= other
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', other.id)], limit=1)
        product = self._product()
        product.with_company(self.company).dnw_receipt_tolerance_id = self._rule(action='block')
        self.company.dnw_unordered_receipt_action = 'block'
        other.dnw_unordered_receipt_action = 'allow'
        # the order is of the second company while the first one is open
        order = self.env['purchase.order'].create({
            'partner_id': self.vendor.id, 'company_id': other.id,
            'picking_type_id': warehouse.in_type_id.id,
            'order_line': [Command.create({'product_id': product.id, 'product_qty': 1000})]})
        order.button_confirm()
        self.assertFalse(order.order_line.dnw_tolerance_set)
        picking = self._receipt(order)
        self._fill(picking, 1080)
        self._add_move(picking, self._product('DNW Extra'), 1)
        self.assertEqual(picking.with_company(self.company).button_validate(), True)
        first = self._order((product, 1000))
        self.assertEqual(first.order_line.dnw_tolerance_over, 5)
