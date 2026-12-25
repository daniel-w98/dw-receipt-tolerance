# Receipt tolerance: functional tests

These tests show that the module does its job. Follow the steps in order. Use a test database, never your real one.

## Before you start

1. Install the Inventory and Purchase apps. Then, in **Apps**, remove the **Apps** filter from the search box, search "Tolerance" and install **Receipt Tolerance** (`dnw_purchase_tolerance`, it installs `dnw_stock_tolerance` too).
2. **Inventory > Configuration > Settings**, tick **Units of Measure & Packagings**, then **Save**.
3. **Settings > Users & Companies > Users**: create the user **Warehouse Worker** with Inventory = **User** and no Purchase right. Do not give **Tolerance Limits**. Set a password of your own.
4. "You" below means the administrator, who has the permission **Pass tolerance limits**.
5. **Purchase > Configuration > Receipt Tolerances > New**: create these rules.

| Name | Allowed Over (%) | Allowed Under (%) | Action |
|---|---|---|---|
| Steel warn | 5 | 0.5 | Warn |
| Steel block | 5 | 0.5 | Block |
| Loose | 20 | 10 | Allow |

**Make a product:** **Purchase > Products > Products > New**. Product type **Goods**, unit **kg**. Choose the rule in **Receipt Tolerance** on the **Purchase** tab when a test asks for it. Use a new product in each test.

**Make an order:** **Purchase > Orders > Purchase Orders > New**. Choose vendor **Test Vendor**, add the product and quantity, **Confirm Order**. Create "Test Vendor" the first time.

**Receive:** on the order, click **Receive** (or the **Receipt** button at the top). On the **Operations** tab, type the received amount in **Quantity**, then **Validate**.

Quantities may show with decimals, for example 1,000.00 kg.

## Tests

### FT-TOL-01 Without a rule, Odoo works as before
Requirements: TOL-01
- Setup: product "Plain sheet", no rule. No company default.
- Steps: order 1,000. Receive 998 and validate. Order 10 of a new plain product, receive 15 and validate.
- Expected: the first receipt asks "Create Backorder?". The second is accepted with no message.

### FT-TOL-02 A small shortage closes by itself
Requirements: TOL-03, TOL-04, TOL-06, TOL-10
- Setup: product "Sheet A", rule Steel warn.
- Steps: order 1,000. On the order, show the optional columns **Over %** and **Under %**. Receive 998 and validate.
- Expected: the columns show 5 and 0.5. No question and no backorder. The receipt is Done, the order shows 998 received and 1,000 ordered. A note on the receipt and on the order says 2 kg were closed within tolerance.

### FT-TOL-03 A bigger shortage is still asked
Requirements: TOL-06
- Setup: product "Sheet B", rule Steel warn.
- Steps: order 1,000. Receive 994 and validate. Choose **Create Backorder**.
- Expected: Odoo asks as usual. A backorder for 6 kg is created. No tolerance note.

### FT-TOL-04 Too much: warn and give a reason
Requirements: TOL-07, TOL-08, TOL-10
- Setup: product "Sheet C", rule Steel warn.
- Steps: log in as Warehouse Worker. Receive an order of 1,000 (created by you) with 1,080, **Validate**. First click **Go back**. Validate again, type "Vendor sent a full coil", click **Continue**.
- Expected: the window "Outside the limits" says ordered 1,000, allowed up to 1,050, total 1,080. After Go back the receipt is not Done. After Continue it is Done, and the receipt and order each have a note with the worker's name, the quantities and the reason.

### FT-TOL-05 Block stops a normal user
Requirements: TOL-08, TOL-09
- Setup: product "Sheet D", rule Steel block.
- Steps: as Warehouse Worker, receive 1,080 of 1,000 and validate. Then change Quantity to 1,050 and validate.
- Expected: first an error: "... the total would be 1,080 kg, but only 1,050 kg is allowed ...". Nothing enters stock. Then 1,050 is accepted with no window.

### FT-TOL-06 A permitted user may pass a block
Requirements: TOL-09, TOL-10
- Setup: product "Sheet E", rule Steel block.
- Steps: order 1,000. As you, receive 1,080, validate, type a reason, **Continue**.
- Expected: the window appears instead of the error. The receipt is Done and the reason is in the notes.

### FT-TOL-07 Part receipts are added together
Requirements: TOL-05, TOL-07
- Setup: product "Sheet F", rule Steel block.
- Steps: order 1,000. Receive 600, choose **Create Backorder**. Open the backorder, as Warehouse Worker receive 460, validate. Then change to 398 and validate.
- Expected: 460 is refused (total 1,060). 398 is accepted (total 998): no backorder, order line closed.

### FT-TOL-08 The most specific rule wins
Requirements: TOL-03
- Setup: **Settings > Purchase**, set **Default Receipt Tolerance** = Loose, Save. On Test Vendor set **Receipt Tolerance** = Steel block. Create category "Steel" (**Purchase > Configuration > Products > Categories**) with Steel warn. Create product P1 with rule Loose in category Steel, P2 without rule in category Steel, P3 without rule and without that category. Create a second vendor without a rule and product P4 without rule.
- Steps: order 100 of P1, P2, P3 from Test Vendor, and 100 of P4 from the second vendor. Confirm and show the two tolerance columns.
- Expected: P1 shows 20 / 10 (product). P2 shows 5 / 0.5 (category). P3 shows 5 / 0.5 (vendor, Block). P4 shows 20 / 10 (company).
- Afterwards: clear the company default and the vendor rule.

### FT-TOL-09 Changing a rule does not touch open orders
Requirements: TOL-04
- Setup: product "Sheet G", rule Steel block.
- Steps: order 1,000. Then change Steel block to Over 20. As Warehouse Worker receive 1,080 and validate. Make a second order of the same product.
- Expected: the old order is still blocked at 1,050. The new order shows 20.
- Afterwards: set Over back to 5.

### FT-TOL-10 A second line cannot get around the block
Requirements: TOL-05, TOL-09
- Setup: product "Sheet H", rule Steel block.
- Steps: order 1,000. As Warehouse Worker, open the receipt, keep Quantity 1,000, **Add a Product** Sheet H with quantity 500, save, **Validate**. If Odoo first asks about moves with no demand, click **Keep lines**.
- Expected: error, total 1,500, allowed 1,050.

### FT-TOL-11 A product nobody ordered
Requirements: TOL-11
- Setup: **Settings > Purchase**, **Unordered Products** = Block, Save.
- Steps: order 10 of "Ordered item". As Warehouse Worker, on its receipt use **Add a Product** to add "Extra item", quantity 3, validate. If Odoo first asks about moves with no demand, click **Keep lines**. Then set the setting to Warn and validate again, giving a reason.
- Expected: Block gives an error that "Extra item" is not on the purchase order. (With Allow, Odoo 20 accepts this receipt, also from a user without Purchase rights.) Warn shows the window, and after Continue the receipt is Done. Nothing changes on the ordered product.
- Afterwards: set it back to Allow.

### FT-TOL-12 One receipt, two results
Requirements: TOL-06
- Setup: products "Sheet I" and "Bar J", rule Steel warn on both.
- Steps: order 1,000 of each on one order. Receive 998 of Sheet I and 500 of Bar J, validate, **Create Backorder**.
- Expected: the backorder has only Bar J, 500. Sheet I is closed with a note.

### FT-TOL-13 A waiting customer delivery is told
Requirements: TOL-15
- Setup: install Sales. In **Inventory > Configuration > Settings** tick **Replenish on Order (MTO)**. Product "Sheet K" with rule Steel warn, route **Replenish on Order (MTO)** on the Inventory tab, and Test Vendor on the Purchase tab. The **Buy** route comes from the warehouse.
- Steps: **Sales**, new quotation for 1,000 of Sheet K, **Confirm**. Open the purchase order Odoo made, **Confirm Order**. Receive 998.
- Expected: the sales delivery has a note that 2 kg were closed short. The delivery is not changed by the module.

### FT-TOL-14 Billing on ordered quantity is protected
Requirements: TOL-14
- Setup: product "Sheet L", rule Steel warn. On the Purchase tab set **Control Policy** = **On ordered quantities**.
- Steps: order 1,000. Receive 998 and validate.
- Expected: Odoo asks "Create Backorder?". The line is not closed by the rule.

### FT-TOL-15 A second company has its own rule
Requirements: TOL-03, TOL-17
- Setup: create a second company with a warehouse. Set Sheet M's **Receipt Tolerance** to Steel block while company 1 is selected, and leave it empty while company 2 is selected.
- Steps: make one order for 1,000 in each company. Show the tolerance columns.
- Expected: company 1 shows 5 / 0.5. Company 2 shows 0 / 0, and receiving 1,080 there is accepted with no message.

### FT-TOL-16 Removing the module leaves Odoo as before
Requirements: TOL-18
- Setup: run this last.
- Steps: **Apps**, remove the **Apps** filter, search "Tolerance". On **Stock Tolerance Rules** (`dnw_stock_tolerance`) open the menu on the card, choose **Uninstall** and confirm. Open an old order and receipt, then repeat FT-TOL-01.
- Expected: old orders, receipts and notes are still there. Odoo asks about backorders and accepts excess as usual.

### FT-TOL-17 Receipt Differences
Requirements: TOL-19
- Setup: rule Steel warn on two products. Two vendors.
- Steps: vendor 1, order 1,000 at 1.40, receive 1,080 and accept with a reason. Vendor 2, order 300 at 9.20, receive 281, choose **No Backorder**. Vendor 2, order 240, receive 120, choose **Create Backorder**. As purchase administrator open **Purchase > Reporting > Receipt Differences**.
- Expected: vendor 1 has 1 line over, value 112.00. Vendor 2 has 1 line short, value 174.80. The third order is not in the table. Remove the filter **Differences** in the list: it is there as Open.

### FT-TOL-18 Accepted Outside Limits
Requirements: TOL-20
- Setup: after FT-TOL-17.
- Steps: as Inventory administrator open **Inventory > Reporting > Accepted Outside Limits**, and open the receipt.
- Expected: the receipt of 1,080 is in the list with your name, the date and the reason. The receipt shows the same and you cannot change it.
