# Receipt Tolerance

Set once how much difference is acceptable on a receipt. Odoo 17, Community and Enterprise.

- A small shortage closes the order line: no backorder question and no backorder.
- Too much opens a window that asks for a reason, or is blocked.
- A product that is not on the purchase order can be allowed, warned or blocked.

The ordered quantity is never changed.

## Install

Copy `dnw_stock_tolerance` and `dnw_purchase_tolerance` to your addons path, restart Odoo,
update the apps list and install **Receipt Tolerance**. It needs only free Odoo apps
(`purchase_stock`). Installing creates no rule and changes nothing.

## Set up in 5 steps

1. Open **Purchase > Configuration > Receipt Tolerances** and click **New**.
2. Enter a name, Allowed Over (%), Allowed Under (%) and the action.
3. Choose the rule in **Receipt Tolerance** on a product (Purchase tab), a product category or
   a vendor (Sales & Purchase tab). For all other products, set **Default Receipt Tolerance**
   in **Settings > Purchase**.
4. In the same place, choose what happens with **Unordered Products**.
5. Give **Pass tolerance limits** to the people who may pass a block.

The first rule found is used, in this order: product, category then its parent categories,
vendor, company. Limits are calculated and shown in the smaller of the order unit and the
product unit. The rule is saved on the order lines when the order is approved. Show the columns
**Over %** and **Under %** on the order to see it. Changing a rule later
does not change approved orders.

## Example: 1,000 kg

A rule with 5% over, 0.5% under and action Warn:

| Received in total | Result |
|---|---|
| 994 kg | As Odoo: backorder question |
| 998 kg | Closed. No question, no backorder |
| 1,050 kg | Accepted |
| 1,080 kg | Window asks for a reason |

| Action | Above the allowed quantity |
|---|---|
| Allow | Accepted. Only the shortage rule is used |
| Warn | Everyone who can validate may continue with a reason |
| Block | Needs the permission and a reason |

## Reports

- **Purchase > Reporting > Receipt Differences**: ordered against received for each order line, with
  the difference in quantity, percent and value. Grouped by vendor, over and short. The list opens
  the order. A line that still waits for goods is shown as open, not as short.
- **Inventory > Reporting > Accepted Outside Limits**: receipts that somebody accepted outside the
  limits, with who, when and why. The same three fields are on the receipt.

Purchase administrators see the first report and Inventory administrators the second.

## Permissions

| Who | Rules |
|---|---|
| Inventory user, purchase user | Read |
| Inventory administrator, purchase administrator | Read, create, change, delete |

**Pass tolerance limits** (under Inventory, **Tolerance Limits**) is needed to pass a block.
Inventory administrators have it by default.

A warehouse user without Purchase rights can validate and continue past a warning, and so can a
purchase user who is allowed to validate receipts. With the Enterprise Quality app installed, Odoo
itself refuses receipts to a user without Inventory rights.

## Before you use it

- A line is not closed while another receipt for it is still open.
- A closed shortage is not coming. A sales delivery that waits for the full quantity stays
  short. Linked deliveries (make to order) get a note. Others do not.
- A reordering rule may buy the missing quantity again.
- A product billed on ordered quantities (Control Policy) is never closed, because the bill
  would be for the full quantity. The excess check still applies.

## Known limits

- In the Enterprise Barcode app the bridge module
  [Receipt Tolerance Barcode](../dnw_purchase_tolerance_barcode/README.md) is needed. Without it
  Barcode announces a backorder for a line that is closed. It installs itself when Barcode is
  installed. Tested in a desktop browser only, without a scanner or a phone.
- Odoo stores move quantities in the product unit with 2 decimals. With a large product unit
  such as tonnes, set more decimals in "Product Unit of Measure" for exact figures.

- Deliveries, internal transfers and vendor bills are not checked.
- Odoo 17 does not add an accepted unordered product to the purchase order. It is received into
  stock. After a warning was passed, the notes name it.
- Kit lines are not checked and not closed. A kit part added by hand counts as not ordered.
- Orders approved before the installation have no limits.
- Raising the ordered quantity after a close brings the closed rest back.
- An exchange return with "Update quantities on SO/PO" off can be blocked.
- Only a direct `_action_done` call from code passes a Warn rule without a reason.
- One blocked receipt stops all receipts validated together.
- With two or three step receipts, Odoo 17 makes the next transfers when the order is confirmed, for the
  full quantity. After a short close they still show it. Choose **No Backorder** there. Plain Odoo 17
  does the same. Two steps are tested.
- With multi-step deliveries, the note is on the transfer to the customer (from the code, tested
  with one step).
- **Receipt Differences** uses the ordered quantity of today. If the order was changed after the receipt, the row changes too.
- A line added by hand on the receipt, for a product that is also on the order, is not linked to the order line. The report then shows the order line as short.
- A product that is not on the order gives no row when Odoo does not add it to the order.
- Values are in the currency of each company. Do not add up companies with different currencies.
- Receipts accepted before this version are not in **Accepted Outside Limits**. The reason is only in their history.
- Do not install together with OCA `purchase_stock_restrict_over_receipt`, which blocks every
  excess (from its description, not tested).

## Technical notes

- New fields: `dnw_receipt_tolerance_id` on product template, category, partner (all per
  company) and company; `dnw_unordered_receipt_action` on company; `dnw_tolerance_set`,
  `dnw_tolerance_over`, `dnw_tolerance_under`, `dnw_tolerance_action` on purchase order lines.
  Users and imports cannot write the last four.
- `dnw.receipt.difference` is a read only report model. It stores nothing.
- Extended methods: `purchase.order.button_approve`, `purchase.order.line.create` and `write`,
  `stock.picking._check_backorder`, `stock.move._action_done` and
  `_split`.
- Uninstalling removes the rules, fields and saved limits. Orders, receipts and notes stay.

## Upgrade from 1.0.0

Upgrade **Stock Tolerance Rules** (`-u dnw_stock_tolerance`). This also upgrades Receipt Tolerance.
Upgrading only Receipt Tolerance is not enough.

## Tests

```
odoo-bin -d TEST_DATABASE -i dnw_purchase_tolerance \
  --test-tags /dnw_stock_tolerance,/dnw_purchase_tolerance --stop-after-init
```

The tests for kits, dropshipping and subcontracting are skipped when those modules are not
installed.

## Support and licence

[hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev), https://danielwidjojo.dev

LGPL-3. Author: Daniel Widjojo.
