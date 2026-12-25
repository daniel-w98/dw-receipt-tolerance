{
    'name': 'Stock Tolerance Rules',
    'version': '18.0.1.1.0',
    'category': 'Supply Chain/Inventory',
    'summary': 'Inventory tolerance rules for how much more or less than ordered is accepted, used by the module Receipt Tolerance',
    'description': """
Tolerance rules with a percentage over and under, an action (Allow, Warn or Block),
a permission to pass a block and a window that asks for a reason.
Install a module that applies the rules, for example Receipt Tolerance.
""",
    'author': 'Daniel Widjojo, danielwidjojo.dev',
    'website': 'https://danielwidjojo.dev',
    'support': 'hello@danielwidjojo.dev',
    'license': 'LGPL-3',
    'depends': ['stock'],
    'data': [
        'security/dnw_stock_tolerance_security.xml',
        'security/ir.model.access.csv',
        'views/dnw_stock_tolerance_views.xml',
        'views/stock_picking_views.xml',
        'wizard/dnw_stock_tolerance_warning_views.xml',
    ],
    'images': ['static/description/cover.png'],
    'installable': True,
    'application': False,
}
