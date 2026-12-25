from odoo import fields, models
from odoo.tools import SQL


class DnwReceiptDifference(models.Model):
    _name = 'dnw.receipt.difference'
    _description = 'Receipt Difference'
    _auto = False
    _order = 'date_received desc, id desc'

    order_id = fields.Many2one('purchase.order', string='Purchase Order', readonly=True)
    order_line_id = fields.Many2one('purchase.order.line', string='Order Line', readonly=True)
    partner_id = fields.Many2one('res.partner', string='Vendor', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    categ_id = fields.Many2one('product.category', string='Product Category', readonly=True)
    user_id = fields.Many2one('res.users', string='Buyer', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one('res.currency', string='Currency', readonly=True)
    date_order = fields.Datetime(string='Order Date', readonly=True)
    date_received = fields.Datetime(string='Received Date', readonly=True)
    uom_id = fields.Many2one('uom.uom', string='Unit', readonly=True)
    ordered = fields.Float(string='Ordered', digits='Product Unit', readonly=True)
    received = fields.Float(string='Received', digits='Product Unit', readonly=True)
    difference = fields.Float(string='Difference', digits='Product Unit', readonly=True)
    difference_percent = fields.Float(string='Difference (%)', readonly=True, aggregator='avg')
    value_over = fields.Monetary(string='Value Over', readonly=True)
    value_short = fields.Monetary(string='Value Short', readonly=True)
    over_percent = fields.Float(string='Allowed Over (%)', readonly=True, aggregator='avg')
    under_percent = fields.Float(string='Allowed Under (%)', readonly=True, aggregator='avg')
    result = fields.Selection(
        [('over', 'Over'), ('short', 'Short'), ('open', 'Still Open'), ('exact', 'Exact'),
         ('unordered', 'Unordered')], string='Result', readonly=True)
    limit_status = fields.Selection(
        [('no_limits', 'No Limits'), ('within', 'Within Limits'), ('outside', 'Outside Limits')],
        string='Limit Status', readonly=True)

    @property
    def _table_query(self):
        """One row per order line of an order with receipts, computed when it is read.

        `m` sums up the stock moves of each line, by the rules Odoo uses for the received
        quantity. `q` puts the quantities in the smaller of the two units, like the limit
        check. `k` counts them in steps of the unit precision, so rounding is the same.
        """
        digits = self.env['decimal.precision'].precision_get('Product Unit')
        inter = self.env.ref('stock.stock_location_inter_company', raise_if_not_found=False)
        # the column only exists with subcontracting
        subcontract = SQL('OR sm.is_subcontract' if 'is_subcontract' in self.env['stock.move']._fields else '')
        return SQL("""
            WITH moves AS (
                SELECT sm.id, sm.purchase_line_id AS line_id, sm.state, sm.date, sm.product_id,
                       COALESCE(dest.usage = 'supplier' OR (origin.id IS NOT NULL AND (
                           origin_source.usage = 'supplier' OR dest.id = %(inter)s)), FALSE) AS is_return,
                       (source.usage IN ('supplier', 'transit') %(subcontract)s) AS counts,
                       origin.id IS NOT NULL AS has_origin,
                       COALESCE(sm.to_refund, FALSE) AS to_refund,
                       COALESCE(origin_dest.usage = 'supplier', FALSE) AS back_from_return
                  FROM stock_move sm
                  JOIN stock_location source ON source.id = sm.location_id
                  JOIN stock_location dest ON dest.id = sm.location_dest_id
             LEFT JOIN stock_move origin ON origin.id = sm.origin_returned_move_id
             LEFT JOIN stock_location origin_source ON origin_source.id = origin.location_id
             LEFT JOIN stock_location origin_dest ON origin_dest.id = origin.location_dest_id
                 WHERE sm.purchase_line_id IS NOT NULL
            ),
            m AS (
                SELECT mv.line_id,
                       COALESCE(bool_or(mv.state NOT IN ('done', 'cancel')
                                        AND NOT mv.is_return AND mv.counts), FALSE) AS waiting,
                       bool_or(mv.state = 'done' AND NOT mv.is_return) AS has_receipt,
                       max(mv.date) FILTER (WHERE mv.state = 'done' AND NOT mv.is_return) AS date_received,
                       bool_or(mv.state = 'done' AND mv.product_id = l.product_id) AS own_done,
                       -- only needed when the order unit is not the product unit
                       sum(CASE WHEN mv.state <> 'done' OR mv.product_id <> l.product_id THEN 0
                                WHEN mv.is_return THEN
                                    CASE WHEN NOT mv.has_origin OR mv.to_refund THEN -detail.quantity ELSE 0 END
                                WHEN mv.counts AND NOT (mv.back_from_return AND NOT mv.to_refund)
                                    THEN detail.quantity
                                ELSE 0 END) AS moved
                  FROM moves mv
                  JOIN purchase_order_line l ON l.id = mv.line_id
                  JOIN product_product p ON p.id = l.product_id
                  JOIN product_template t ON t.id = p.product_tmpl_id
             LEFT JOIN LATERAL (
                       SELECT sum(ml.quantity * move_uom.factor / product_uom.factor) AS quantity
                         FROM stock_move_line ml
                         JOIN uom_uom move_uom ON move_uom.id = ml.product_uom_id
                         JOIN uom_uom product_uom ON product_uom.id = t.uom_id
                        WHERE ml.move_id = mv.id AND mv.state = 'done' AND l.product_uom_id <> t.uom_id
                       ) detail ON TRUE
              GROUP BY mv.line_id
            ),
            o AS (
                SELECT m.*, l.order_id,
                       bool_or(m.has_receipt) OVER order_lines AS order_received,
                       max(m.date_received) OVER order_lines AS order_date_received
                  FROM m
                  JOIN purchase_order_line l ON l.id = m.line_id
                WINDOW order_lines AS (PARTITION BY l.order_id)
            ),
            q AS (
                SELECT l.id, po.id AS order_id, po.partner_id, l.product_id, t.categ_id, po.user_id,
                       po.company_id, c.currency_id, po.date_order,
                       COALESCE(o.date_received, o.order_date_received) AS date_received,
                       t.uom_id, o.waiting,
                       l.product_qty * line_uom.factor / product_uom.factor AS ordered,
                       CASE WHEN l.product_uom_id <> t.uom_id AND o.own_done THEN COALESCE(o.moved, 0)
                            ELSE COALESCE(l.qty_received, 0) * line_uom.factor / product_uom.factor
                       END AS received,
                       -- product units in one limit unit: the smaller of the two units
                       product_uom.factor / LEAST(line_uom.factor, product_uom.factor) AS per_product,
                       l.price_subtotal, l.price_unit * (1 - COALESCE(l.discount, 0) / 100.0)
                           * product_uom.factor / line_uom.factor AS unit_price,
                       COALESCE(NULLIF(po.currency_rate, 0), 1)::numeric AS rate,
                       cur.decimal_places,
                       COALESCE(l.dnw_tolerance_set, FALSE) AS has_limits,
                       COALESCE(l.dnw_tolerance_over, 0)::numeric AS over_percent,
                       COALESCE(l.dnw_tolerance_under, 0)::numeric AS under_percent,
                       %(step)s::numeric AS step
                  FROM o
                  JOIN purchase_order_line l ON l.id = o.line_id
                  JOIN purchase_order po ON po.id = l.order_id
                  JOIN res_company c ON c.id = po.company_id
                  JOIN res_currency cur ON cur.id = c.currency_id
                  JOIN product_product p ON p.id = l.product_id
                  JOIN product_template t ON t.id = p.product_tmpl_id
                  JOIN uom_uom line_uom ON line_uom.id = l.product_uom_id
                  JOIN uom_uom product_uom ON product_uom.id = t.uom_id
                 WHERE po.state IN ('purchase', 'done') AND l.display_type IS NULL AND o.order_received
            ),
            k AS (
                SELECT q.*,
                       round(round(received * per_product, 8) / step) AS total_steps,
                       round(round(ordered * per_product, 8) / step) AS ordered_steps,
                       floor(round(ordered * per_product * (1 + over_percent / 100) / step, 6)) AS most_steps,
                       ceil(round(ordered * per_product * (1 - under_percent / 100) / step, 6)) AS least_steps
                  FROM q
            ),
            r AS (
                SELECT k.*,
                       CASE WHEN ordered = 0 AND total_steps > 0 THEN 'unordered'
                            WHEN total_steps > ordered_steps THEN 'over'
                            WHEN total_steps = ordered_steps THEN 'exact'
                            WHEN waiting THEN 'open'
                            ELSE 'short' END AS result,
                       CASE WHEN total_steps = ordered_steps THEN 0
                            ELSE round(received - ordered, 6) END AS difference,
                       CASE WHEN ordered <> 0 THEN price_subtotal / ordered ELSE unit_price END / rate
                           AS price
                  FROM k
            )
            SELECT id, order_id, id AS order_line_id, partner_id, product_id, categ_id, user_id,
                   company_id, currency_id, date_order, date_received, uom_id,
                   round(ordered, 6) AS ordered,
                   round(received, 6) AS received,
                   difference,
                   CASE WHEN ordered <> 0 THEN round(difference * 100 / ordered, 2) END AS difference_percent,
                   CASE WHEN result IN ('over', 'unordered')
                        THEN round(difference * price, decimal_places) ELSE 0 END AS value_over,
                   CASE WHEN result = 'short'
                        THEN round(-difference * price, decimal_places) ELSE 0 END AS value_short,
                   CASE WHEN has_limits THEN over_percent END AS over_percent,
                   CASE WHEN has_limits THEN under_percent END AS under_percent,
                   result,
                   CASE WHEN NOT has_limits OR ordered = 0 THEN 'no_limits'
                        WHEN result = 'open' THEN NULL
                        WHEN total_steps > most_steps OR total_steps < least_steps THEN 'outside'
                        ELSE 'within' END AS limit_status
              FROM r
            """,
            inter=inter.id if inter else 0, subcontract=subcontract, step=f'{10 ** -digits:.{digits}f}')

    def action_open_order(self):
        """Button of the list: open the order of the line."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'res_model': 'purchase.order',
            'res_id': self.order_id.id, 'view_mode': 'form', 'views': [(False, 'form')]}
