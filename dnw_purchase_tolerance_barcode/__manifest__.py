{
    'name': 'Receipt Tolerance Barcode',
    'version': '17.0.1.0.0',
    'category': 'Supply Chain/Purchase',
    'summary': 'Barcode receipt and barcode backorder: Barcode asks about a backorder only for lines that will really get one',
    'description': """
Bridge between Receipt Tolerance and the Barcode app of Odoo Enterprise.
A line that closes within tolerance is not announced as a backorder.
""",
    'author': 'Daniel Widjojo, danielwidjojo.dev',
    'website': 'https://danielwidjojo.dev',
    'support': 'hello@danielwidjojo.dev',
    'license': 'LGPL-3',
    'depends': ['dnw_purchase_tolerance', 'stock_barcode'],
    'images': ['static/description/cover.png'],
    'assets': {
        'web.assets_backend': [
            'dnw_purchase_tolerance_barcode/static/src/barcode_picking_model.js',
        ],
        'web.qunit_suite_tests': [
            'dnw_purchase_tolerance_barcode/static/tests/*.test.js',
        ],
    },
    'auto_install': True,
    'installable': True,
    'application': False,
}
