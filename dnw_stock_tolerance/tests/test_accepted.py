from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestAccepted(TransactionCase):

    def _transfer(self, env):
        """An empty receipt."""
        warehouse = self.env['stock.warehouse'].search(
            [('company_id', '=', self.env.company.id)], limit=1)
        return env['stock.picking'].create({'picking_type_id': warehouse.in_type_id.id})

    def test_accept_fields_closed_to_users(self):
        worker = self.env['res.users'].create({
            'name': 'dnw_worker', 'login': 'dnw_worker', 'groups_id': [Command.set([
                self.env.ref('base.group_user').id, self.env.ref('stock.group_stock_user').id])]})
        picking = self._transfer(self.env(user=worker))
        with self.assertRaises(UserError):
            picking.write({'dnw_accept_reason': 'x'})
        self.assertFalse(picking.dnw_accept_date)
        picking.sudo().write({'dnw_accept_reason': 'x'})
        self.assertEqual(picking.dnw_accept_reason, 'x')

    def test_accept_list_search_and_menu(self):
        picking = self._transfer(self.env)
        self.assertNotIn('x', picking.copy().mapped('dnw_accept_reason'))
        model = self.env['stock.picking']
        view = self.env.ref('dnw_stock_tolerance.dnw_accepted_view_list')
        self.assertIn('dnw_accept_reason', model.get_view(view.id, 'tree')['arch'])
        self.assertIn('dnw_accept_user_id', model.get_view(view_type='form')['arch'])
        search = self.env.ref('stock.view_picking_internal_search')
        self.assertIn('dnw_accepted', model.get_view(search.id, 'search')['arch'])
        for group in ('dnw_accept_user_id', 'partner_id', 'dnw_accept_date:month'):
            model._read_group([('dnw_accept_date', '!=', False)], [group], ['__count'])
        menu = self.env.ref('dnw_stock_tolerance.dnw_accepted_menu')
        self.assertEqual(menu.parent_id, self.env.ref('stock.menu_warehouse_report'))
