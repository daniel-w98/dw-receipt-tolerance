# Receipt Tolerance: user guide

For Odoo 17, Community and Enterprise. Free, LGPL-3.

## What it does

Goods rarely arrive exactly as ordered. You set once how much difference is acceptable.

- A small shortage closes the order line: no backorder question and no backorder.
- Too much needs a decision: a reason, or a permission and a reason.
- A product that is not on the purchase order can be allowed, warned or blocked.
- Notes on the receipt and the purchase order show what happened.

The ordered quantity is never changed. Only receipts are checked.

The module needs the base module Stock Tolerance Rules. It is installed with it. The base module does nothing on its own.

## Set up in 5 steps

1. Install the module **Receipt Tolerance**. No rule is created and nothing changes yet.
2. Open **Purchase > Configuration > Receipt Tolerances** and click **New**. Enter a name, **Over %**, **Under %** and an **Action**.
3. Choose the rule in the **Receipt Tolerance** field on a product (Purchase tab, block Receiving), a product category, or a vendor (Sales & Purchase tab). For all other products, set **Default Receipt Tolerance** in **Settings > Purchase**.
4. In the same settings block, choose what happens with **Unordered Products**: Allow, Warn or Block.
5. Give **Pass tolerance limits** (Inventory, Tolerance Limits) to the people who may pass a block. Inventory administrators have it by default.

![The list of rules](../dnw_purchase_tolerance/static/description/04_tolerance_rule_ce.png)

![A rule chosen on a product, Purchase tab](../dnw_purchase_tolerance/static/description/05_product_rule_ce.png)

![The two settings under Purchase](../dnw_purchase_tolerance/static/description/06_settings_ce.png)

### Which rule counts

The first rule found is used, and only that one: product, then product category and its parent categories, then vendor, then company.

The limit is saved on the order lines when the order is approved. Changing a rule later does not change approved orders. To see the saved limit, show the columns **Over %** and **Under %** on the order lines.

### The three actions

| Action | When the total is above the limit |
|---|---|
| Allow | Accepted. Only the shortage limit of the rule is used. |
| Warn | A window asks for a reason. Everyone who can validate may continue. |
| Block | A user without the permission gets an error. A user with it gets the window. |

## Daily use

Receive and validate as before.

- **Short within the limit.** The line is closed. No question, no backorder, and a note in the history.
- **Short beyond the limit.** Odoo asks about a backorder, as usual.
- **Over, within the limit.** Accepted.
- **Over the limit.** With Warn, the window **Outside the limits** lists the products. Write a reason and click **Continue**, or click **Go back** and correct the quantity. With Block, ask someone with the permission.

The check counts what was already received on the order line plus what you receive now. Limits also work when you buy in another unit than you stock, for example dozens.

A short receipt that was closed, with its note:

![Receipt of 998 of 1,000 kg with the note closed within tolerance](../dnw_purchase_tolerance/static/description/02_closed_without_backorder_ce.png)

The window when there is too much:

![The window Outside the limits with a reason](../dnw_purchase_tolerance/static/description/01_warning_window_ce.png)

The message when a Block rule stops a user without the permission:

![Message that 560 kg is more than the 510 kg allowed](../dnw_purchase_tolerance/static/description/03_block_message_ce.png)

## Reports

### Which vendors deliver too much or too little?

Purchase administrators open **Purchase > Reporting > Receipt Differences**. The table shows each vendor with the number of lines received over and short, and their value at the order price.

![Differences by vendor](../dnw_purchase_tolerance/static/description/07_receipt_differences_ce.png)

In this example Northgate Steel delivered too much four times, worth 435.20. Lindqvist Metals was short three times, worth 441.20.

Switch to the list to see each order line. The button at the end of a row opens the order.

![Differences for each order line](../dnw_purchase_tolerance/static/description/08_difference_list_ce.png)

- The report opens with the filter **Differences**. Remove it to see exact receipts and open lines too.
- **Result** is Over, Short, Exact, Open or Not Ordered. Open means that a receipt is still waiting, so nothing is counted as short yet.
- **Limit Status** says whether the difference is within the limits saved on the order line.

### Who accepted this?

Inventory administrators open **Inventory > Reporting > Accepted Outside Limits**. It lists every receipt that somebody accepted in the window **Outside the limits**, with the reason.

![Accepted receipts with the reason](../dnw_purchase_tolerance/static/description/09_accepted_outside_limits_ce.png)

The receipt itself shows the same person, date and reason. Nobody can change them later.

## Examples with numbers

Order 1,000 kg of steel coil. Rule: 5% over, 0.5% under, action Warn.

| Received in total | Result |
|---|---|
| 994 kg | Short by more than 0.5%. Backorder question, as usual. |
| 998 kg | Closed. No question, no backorder. |
| 1,050 kg | Accepted. This is exactly the limit. |
| 1,080 kg | A window asks for a reason. |

Part deliveries: 600 kg arrive and you make a backorder. Later 480 kg arrive. The total would be 1,080 kg, so the second receipt asks for a reason.

Block: order 500 kg with 2% over and action Block. The limit is 510 kg. A receipt of 560 kg is refused to a user without the permission.

## Questions and answers

**Does installing change how we receive?**
No. There is no rule after installation, and unordered products are allowed.

**Can the warehouse work without Purchase rights?**
Yes. A warehouse user can validate, continue past a warning and get the notes.

**A purchase user cannot validate receipts.**
With the Enterprise Quality app installed, Odoo itself refuses receipts to a user without Inventory rights.

**Why was my line not closed?**
Check these: the order was approved before installation or without a rule; the product is billed on ordered quantities; another receipt for the line is still open; the shortage is larger than the limit.

**Is the vendor bill checked?**
No.

**We already use version 1.0.0. How do we get the reports?**
Upgrade **Stock Tolerance Rules** (`-u dnw_stock_tolerance`). This also upgrades Receipt Tolerance. Upgrading only Receipt Tolerance is not enough.

**Can we remove the module?**
Yes. Rules, fields and saved limits are removed. Orders, receipts and notes stay.

## Limits

- Only receipts are checked. Deliveries, internal transfers and vendor bills are not.
- A product billed on ordered quantities (Control Policy) is never closed short, because the bill would be for the full quantity. The check for too much still applies.
- In Enterprise Barcode, the bridge module Receipt Tolerance Barcode installs itself, and Barcode asks about a backorder only for lines that really get one. Tested in a desktop browser only, without a scanner or a phone.
- A closed shortage is not coming. A sales delivery that waits for the full quantity stays short. Only linked deliveries (make to order) get a note.
- With two or three step receipts, Odoo 17 has already made the next transfers for the full quantity. Choose **No Backorder** there, as without the module.
- A reordering rule may buy the missing quantity again.
- A line is not closed while another receipt for it is still open.
- Orders approved before the installation have no limits.
- Kit lines are not checked and not closed.
- Odoo keeps move quantities in the product unit with 2 decimals. With a large unit such as tonnes, set more decimals in "Product Unit of Measure" for exact figures.
- One blocked receipt stops all receipts validated together.
- Raising the ordered quantity after a close brings the closed rest back.
- An exchange return with "Update quantities on SO/PO" off can be blocked.
- **Receipt Differences** uses the ordered quantity of today. If the order was changed after the receipt, the row changes too.
- A line added by hand on the receipt, for a product that is also on the order, is not linked to the order line. The report then shows the order line as short.
- A product that is not on the order gives no row when Odoo does not add it to the order.
- Values are in the currency of each company. Do not add up companies with different currencies.
- Receipts accepted before this version are not in **Accepted Outside Limits**. The reason is only in their history.
- Do not install together with OCA `purchase_stock_restrict_over_receipt`, which blocks every excess (from its description, not tested).

## Contact

Free help by email with a problem in the module: hello@danielwidjojo.dev. Website: https://danielwidjojo.dev
