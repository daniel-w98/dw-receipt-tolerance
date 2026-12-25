{
    'name': 'Receipt Tolerance',
    'version': '17.0.1.1.0',
    'category': 'Supply Chain/Purchase',
    'summary': 'Purchase tolerance and receiving tolerance: close small shortages, warn or block an over receipt that brings too much',
    'description': """
Set tolerance limits per product, category, vendor or company.
A small shortage closes the order line without a backorder. Too much asks for a reason
or is blocked. Products that are not on the purchase order can be warned or blocked.
""",
    'author': 'Daniel Widjojo, danielwidjojo.dev',
    'website': 'https://danielwidjojo.dev',
    'support': 'hello@danielwidjojo.dev',
    'license': 'LGPL-3',
    'depends': ['dnw_stock_tolerance', 'purchase_stock'],
    'data': [
        'security/ir.model.access.csv',
        'security/dnw_receipt_difference_security.xml',
        'views/dnw_stock_tolerance_menus.xml',
        'views/product_views.xml',
        'views/res_partner_views.xml',
        'views/res_config_settings_views.xml',
        'views/purchase_order_views.xml',
        'report/dnw_receipt_difference_views.xml',
    ],
    'images': ['static/description/cover.png'],
    'installable': True,
    'application': False,
}
