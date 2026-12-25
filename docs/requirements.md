# Receipt tolerance: requirements

Odoo 20, Community and Enterprise. Modules `dnw_stock_tolerance` (base) and `dnw_purchase_tolerance`.

## Background

Odoo has no setting for how much difference is acceptable on a receipt. A buyer orders 1,000 kg of steel. The truck brings 998 kg, and Odoo asks about a backorder for 2 kg that will never come. Next time the vendor brings 1,500 kg, and Odoo accepts it.

**Example** with a rule of 5% over, 0.5% under, action Warn, on 1,000 kg:

| Received in total | Result |
|---|---|
| 994 kg | As Odoo: backorder question |
| 998 kg | Closed. No question, no backorder |
| 1,050 kg | Accepted |
| 1,080 kg | Window asks for a reason |

**Goal:** set the limits once. Small shortages close by themselves. Large excesses warn or stop before they enter stock.

**Users:** the purchase manager sets rules. The warehouse worker validates as before. The inventory administrator may pass a block with a reason.

## Gap

| Need | Standard Odoo 20 | Module adds |
|---|---|---|
| Limit on receiving too much | None in Community. Enterprise: Barcode has "Allow extra products" (other products only). Quality tolerance is for measured values | A percentage with Allow, Warn or Block |
| Close a small shortage | Ask, Always or Never per operation type. No percentage | A percentage per order line |
| Limits per product, category, vendor, company | None | Rules |
| Products not on the order | A warehouse user may receive them after a question about moves with no demand. Added to the order after validation | Allow, Warn or Block |
| Reason and permission | None | Both, written in the history |

## Requirements

**TOL-01 Safe install** (must). Installing creates no rule and changes no behaviour. Unordered Products is Allow.
Accept: with no configuration, excess, shortage and extra products behave as in Odoo.

**TOL-02 Rule** (must). A rule has name, over %, under %, action (default Warn), company (empty = all) and active.
Accept: values below 0, or under above 100, are refused. An archived rule is ignored when limits are saved.

**TOL-03 Rule choice** (must). Order: product, product category then its parents, vendor (the commercial company), company default. The first rule found wins completely.
Accept: a product rule beats a vendor rule, even if weaker. An archived rule, or one of another company, is skipped. No rule found: the line behaves as Odoo.

**TOL-04 Saved on approval** (must). Over, under and action are copied to each order line when the order is approved, and to a line added later or whose product changes. Reapproval copies again. Duplicated orders do not copy them.
Accept: changing or deleting a rule leaves approved lines unchanged. Orders approved before installation have no limits. A user or import cannot set the saved values.

**TOL-05 What is counted** (must). Total = received on the order line (returns already subtracted by Odoo) + quantity received now. Limits and shown quantities use the smaller of the order line's unit and the product's unit (the one with the smaller factor).
Accept:
- 1 tonne ordered at 0.5% under and 0% over: 995 kg closes, 994 kg does not, 1,001 kg is too much. The same with 1,000 kg ordered of a product in tonnes.
- Only moves from a vendor or transit location, or subcontract receipts, count.
- If anything on a transfer is picked, only picked quantities count. Otherwise all count.
- A move without an order line counts for the first line of the same product with ordered quantity above 0.
- Only lines receiving more than 0 now are checked.

**TOL-06 Close enough** (must). If total >= ordered × (1 − under %), rounded up to the "Product Unit" precision, and below ordered, the line is closed: no backorder question, no backorder. Ordered quantity is never changed. A line is not closed while another receipt move of it (vendor, transit or subcontract source, not done or cancelled) is open outside this validation: then no note, and Odoo behaves as usual. The Enterprise Barcode screen needs its bridge module, see known limits.
Accept: other short lines on the same receipt still get Odoo's question and backorder. Works also with operation type "Always". Odoo's "Split" button works as before. Under 0 closes nothing.

**TOL-07 Too much** (must). Too much: total > ordered × (1 + over %), rounded down to the "Product Unit" precision. Exactly on the limit is allowed. Checked before validation, also for part receipts.
Accept: 1,050 passes, 1,050.5 does not, on 1,000 at 5%.

**TOL-08 Allow, Warn, Block** (must).
- Allow: excess is not checked.
- Warn: a window lists the lines and requires a reason. Everyone who can validate may continue, also a purchase user without Inventory rights.
- Block: a user without the permission gets an error. A user with it gets the window.

Accept: block beats warn on the same validation. "Go back" changes nothing. Several receipts validated together give one window or error, and one blocked line stops all.

**TOL-09 Permission** (must). "Pass tolerance limits" is a separate group. Inventory administrators have it by default.
Accept: the block also applies to validation by code or API. It is passed only with both the permission and a reason. The marker alone, sent by a user without the permission, does not pass. A Warn is passed on validation only with a window made for this user and these receipts. Nobody can create the window or change what it lists; users only write the reason.

**TOL-10 History** (must). After a validation actually happens, a note is written on the receipt and purchase order when someone continued past a limit (user, quantities, reason), and when a line was closed short. Closed lines give one note per receipt, one per order and one per waiting delivery, with one sentence per line.
Accept: nothing is written if the user cancels a window.

**TOL-11 Unordered products** (must). Company setting Allow (default), Warn or Block. Unordered: a move on a purchase receipt whose product is on no order line with ordered quantity above 0 (kit parts excepted).
Accept: checked before Odoo adds it to the order. Works without any rule. Permission as TOL-08.

**TOL-12 Kits** (must). Moves whose product differs from the order line's product are not checked or closed.
Accept: exact and partial kit receipts behave as Odoo. No dependency on manufacturing.

**TOL-13 Other flows** (must). Dropship, subcontracting and transit vendors follow the same rules. Later steps of two and three step receipts, returns to vendor, receipts without purchase order, POS and manufacturing are not checked.
Accept: 998 closed at the first step moves through the next step with no new question.

**TOL-14 Billed on ordered quantity** (must). A line whose product has Control Policy "On ordered quantities" is never closed by a rule. The excess check still applies.
Accept: 998 of 1,000 asks the backorder question.

**TOL-15 Waiting delivery** (should). When a line closes short, a note is posted on each unfinished delivery linked through the chain of moves (make to order).
Accept: no linked delivery, no note, no error. The delivery itself is not changed.

**TOL-16 Access** (must). Inventory users and purchase users read rules. Inventory and purchase administrators create, change and delete. An access rule limits rules to the user's companies.
Accept: a warehouse user without Purchase rights validates, continues and gets the notes, with no access error.

**TOL-17 Two companies** (must). Rule fields on product, category and vendor differ per company. The default rule and Unordered Products belong to the company. The order's company decides, not the company the user has open.

**TOL-19 Receipt Differences** (should, version 1.1.0). A report for purchase administrators compares ordered and received for each order line, in quantity, percent and value, for each vendor. A line with an open receipt is not short. Other units, returns and several companies are counted right.

**TOL-20 Accepted Outside Limits** (should, version 1.1.0). The receipt keeps who accepted it outside the limits, when and why. Users cannot change this. Inventory administrators have a list of these receipts.

**TOL-18 Uninstall** (must). Both modules uninstall cleanly on Community and Enterprise.
Accept: rules, fields and saved limits go. Orders, receipts and notes stay. Odoo behaves as before.

## Exact texts

### Menus and places
- `dnw_stock_tolerance`: Inventory > Configuration > **Tolerance Rules**.
- `dnw_purchase_tolerance`: Purchase > Configuration > **Receipt Tolerances** (same list, page title **Receipt Tolerances**).
- Field **Receipt Tolerance**: product form (Purchase tab, block **Receiving**, visible to every purchase user), product category form, vendor form (Sales & Purchase tab, Purchase group).
- Settings > Purchase, block **Receipt Tolerance**: **Default Receipt Tolerance**, **Unordered Products**.
- Purchase order lines, optional columns, hidden by default: **Over %**, **Under %**.
- Permission: privilege **Tolerance Limits** (category Supply Chain), group **Pass tolerance limits**.

### Fields and help

| Label | Help text |
|---|---|
| Name | A short name, for example "Steel 5%". |
| Allowed Over (%) | How much more than ordered is accepted. 5 means 5%. |
| Allowed Under (%) | A shortage up to this percentage closes the line without a backorder. |
| Action | What happens above the allowed quantity. |
| Company | Leave empty to use the rule in all companies. |
| Receipt Tolerance | Limits for receiving. Product comes first, then category, vendor and company. |
| Default Receipt Tolerance | Used when the product, category and vendor have no rule. Small shortages then close without a backorder: a waiting delivery stays short, and a reordering rule may buy the rest again. |
| Unordered Products | What happens when a receipt has a product that is not on the purchase order. |

Action values: **Allow**, **Warn**, **Block**.

### Window
Title **Outside the limits**. One line per problem:
- `{product}: ordered {qty} {unit}, allowed up to {qty} {unit}, this receipt brings the total to {qty} {unit}.`
- `{product}: not on the purchase order, this receipt brings {qty} {unit}.`

Field **Reason** (required). Buttons **Continue**, **Go back**.

### Errors
- `{product}: the total would be {qty} {unit}, but only {qty} {unit} is allowed. Reduce the quantity, or ask someone with the permission 'Pass tolerance limits'.`
- `{product}: this product is not on the purchase order. Remove it from the receipt, or ask someone with the permission 'Pass tolerance limits'.`
- With several receipts, each line starts with `{receipt} - `.
- `Please give a reason.` (an empty reason may show Odoo's own required field message instead).
- `Allowed Over (%) must be 0 or more.`
- `Allowed Under (%) must be between 0 and 100.`
- `The saved tolerance limits cannot be changed by hand.`

### Notes
- `{user} accepted {receipt} outside the limits. Reason: {reason}` then the window lines.
- `{receipt} closed within tolerance. {product}: ordered {qty} {unit}, received {qty} {unit}. No backorder for the missing {qty} {unit}.`
- On a delivery: `{receipt} ({order}) closed {qty} {unit} of {product} short, within tolerance. No more is coming from that order line. Check whether this delivery can go out with less.`

## Out of scope and known limits
Out of scope: deliveries, internal transfers, vendor bill checks, older Odoo versions.

- A delivery not linked to the order (make to stock) gets no note.
- A reordering rule may buy the missing quantity again.
- Raising the ordered quantity after a close brings the closed rest back.
- An exchange return with "Update quantities on SO/PO" off can be blocked.
- Only a direct `_action_done` call from code passes a Warn rule without a reason.
- Odoo stores move quantities in the product unit with 2 decimals. With a large product unit such as tonnes, set more decimals in "Product Unit" for exact figures.
- One blocked receipt stops all receipts validated together.
- Enterprise Barcode needs the bridge module Receipt Tolerance Barcode, see [its requirements](barcode-requirements.md). Without it Barcode announces a backorder for a line that is closed. Barcode was tested in a desktop browser only, without a scanner or a phone.
- Do not install together with OCA `purchase_stock_restrict_over_receipt`, which blocks every excess (from its description, not tested).

## Decisions

| Plan silent on | Choice | Reason |
|---|---|---|
| Menus | Both menus, different names | The plan names both places; the base works alone |
| Default holder of the permission | Inventory administrators | The plan's warehouse manager |
| How the permission is shown | Own privilege under Supply Chain | Easy to find |
| Reason for a direct Block pass | Permission and reason both required | Safest |
| Control Policy is read | At validation, not saved | The bill follows the current product |
| Line with ordered quantity 0 | Counts as not ordered | Nothing was agreed |
| Archived or other-company rule | Skipped | Nobody expects it to apply |
| Reapproval, product change | Save limits again | Same as a new line |
| Notes for short close | Also with operation type "Never" or "No Backorder" | One simple rule |
| Which delivery gets the note | Linked deliveries only | Other links would be guesses |
| Unfinished other receipts | Not touched | Never cancel a person's work |
| Settings access | Standard Odoo (Settings administrator) | No new way to change settings |
| Order line columns | Over and under only | As the plan |
