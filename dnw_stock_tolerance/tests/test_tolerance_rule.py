from psycopg2 import IntegrityError

from odoo.exceptions import AccessError
from odoo.fields import Command
from odoo.tests import Form, TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install')
class TestToleranceRule(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Rule = cls.env['dnw.stock.tolerance']

    def _user(self, login, group):
        """An internal user with one Inventory group only."""
        return self.env['res.users'].create({
            'name': login, 'login': login,
            'group_ids': [Command.set([self.env.ref('base.group_user').id, self.env.ref(group).id])],
        })

    def test_tol_02_defaults_and_form(self):
        with Form(self.Rule) as form:
            form.name = 'Steel 5%'
            form.over_percent = 5
        rule = form.record
        self.assertEqual(rule.action, 'warn')
        self.assertFalse(rule.company_id)
        self.assertTrue(rule.active)

    def test_tol_02_limits_refused(self):
        for values, text in (
                ({'over_percent': -1}, 'Allowed Over'),
                ({'under_percent': -1}, 'Allowed Under'),
                ({'under_percent': 101}, 'Allowed Under')):
            with self.subTest(values), mute_logger('odoo.sql_db'):
                with self.assertRaisesRegex(IntegrityError, 'check'), self.env.cr.savepoint():
                    self.Rule.create({'name': text, **values})
        self.Rule.create({'name': 'edges', 'over_percent': 0, 'under_percent': 100})
        self.env.flush_all()

    def test_tol_09_inventory_administrator_has_permission(self):
        manager = self._user('dnw_manager', 'stock.group_stock_manager')
        worker = self._user('dnw_worker', 'stock.group_stock_user')
        group = 'dnw_stock_tolerance.dnw_group_pass_tolerance'
        self.assertTrue(manager.has_group(group))
        self.assertFalse(worker.has_group(group))

    def test_tol_16_inventory_access(self):
        rule = self.Rule.create({'name': 'r'})
        worker = self._user('dnw_worker', 'stock.group_stock_user')
        manager = self._user('dnw_manager', 'stock.group_stock_manager')
        self.assertEqual(rule.with_user(worker).name, 'r')
        with self.assertRaises(AccessError):
            rule.with_user(worker).write({'over_percent': 1})
        with self.assertRaises(AccessError):
            self.Rule.with_user(worker).create({'name': 'x'})
        created = self.Rule.with_user(manager).create({'name': 'x'})
        created.over_percent = 2
        created.unlink()

    def test_tol_16_rules_limited_to_user_companies(self):
        other = self.env['res.company'].create({'name': 'DNW Other Company'})
        hidden = self.Rule.create({'name': 'other', 'company_id': other.id})
        shared = self.Rule.create({'name': 'shared'})
        worker = self._user('dnw_worker', 'stock.group_stock_user')
        found = self.Rule.with_user(worker).search([('id', 'in', (hidden | shared).ids)])
        self.assertEqual(found, shared)
