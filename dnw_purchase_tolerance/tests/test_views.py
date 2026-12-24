from odoo.exceptions import UserError
from odoo.tests import Form, new_test_user, tagged

from .common import ToleranceCommon


@tagged('post_install', '-at_install')
class TestViews(ToleranceCommon):

    def test_tol_04_purchase_order_form(self):
        product = self._product(rule=self._rule())
        with Form(self.env['purchase.order'].with_user(self.env.ref('base.user_admin'))) as form:
            form.partner_id = self.vendor
            with form.order_line.new() as line:
                line.product_id = product
                line.product_qty = 10
        order = form.record
        order.button_confirm()
        with Form(order.with_user(self.env.ref('base.user_admin'))) as form:
            with form.order_line.new() as line:
                line.product_id = product
                line.product_qty = 2
        self.assertEqual(order.order_line.mapped('dnw_tolerance_over'), [5, 5])

    def test_tol_03_rule_fields_on_forms(self):
        rule = self._rule()
        product = self._product()
        category = self.env['product.category'].create({'name': 'DNW Category'})
        for record in (product.product_tmpl_id, category, self.vendor):
            with self.subTest(record._name), Form(record) as form:
                form.dnw_receipt_tolerance_id = rule
            self.assertEqual(record.dnw_receipt_tolerance_id, rule)

    def test_tol_03_purchase_user_sees_the_rule_on_a_product(self):
        user = new_test_user(self.env, 'dnw_buyer', groups='purchase.group_purchase_user')
        arch = self.env['product.template'].with_user(user).get_view(view_type='form')['arch']
        self.assertIn('dnw_receipt_tolerance_id', arch)

    def test_tol_11_settings(self):
        rule = self._rule()
        with Form(self.env['res.config.settings']) as form:
            form.dnw_receipt_tolerance_id = rule
            form.dnw_unordered_receipt_action = 'warn'
        form.record.execute()
        self.assertEqual(self.company.dnw_receipt_tolerance_id, rule)
        self.assertEqual(self.company.dnw_unordered_receipt_action, 'warn')

    def test_tol_08_warning_window(self):
        order = self._order((self._product(rule=self._rule()), 100))
        picking = self._receipt(order)
        self._fill(picking, 200)
        warning = self._open_warning(picking)
        with Form(warning) as form:
            form.reason = 'Full pallet'
        warning.action_continue()
        self.assertEqual(picking.state, 'done')

    def test_tol_05_line_added_in_receipt_form(self):
        product = self._product(rule=self._rule(action='block'))
        order = self._order((product, 1000))
        picking = self._receipt(order)
        with Form(picking.with_user(self.worker)) as form:
            with form.move_ids_without_package.new() as move:
                move.product_id = product
                move.quantity = 500
        with self.assertRaisesRegex(UserError, '1,500.00 kg, but only 1,050.00 kg'):
            self._validate(picking)
