# Receipt tolerance in Barcode: functional tests

Odoo 20 Enterprise, test database only. These are steps to run, not results.

## Before you start

1. Do "Before you start" in `functional-tests.md` (Test Vendor, Warehouse Worker, rule **Steel warn**: over 5, under 0.5, Warn).
2. Install **Barcode**. Check in **Apps** that **Receipt Tolerance Barcode** is installed; if not, install it.
3. Make products A and B (Goods, **Track Inventory** by quantity, unit kg, **Receipt Tolerance** = Steel warn) unless a test says otherwise. Use new products in each test.
4. Order: **Purchase > Orders > Purchase Orders > New**, 1,000 of each product, **Confirm Order**.
5. Receive: **Barcode > Operations > Receipts**, open the receipt, tap the pencil on a line, type the quantity, save, then **Validate**.
6. Operation type: **Inventory > Configuration > Operations Types > Receipts**, **Create Backorder** = Ask.

## Tests

### FT-BAR-01 All short lines close
Requirements: BAR-02, BAR-09
- Steps: order A. Receive 998, **Validate**.
- Expected: no **Incomplete Transfer**. Receipt Done, no backorder, message "Closed within tolerance, no backorder for: A." The order has the tolerance note for 2 kg.

### FT-BAR-02 A line outside tolerance is still asked
Requirements: BAR-03, BAR-09
- Steps: order A and B. Receive A 998, B 900. **Validate**, then **Stay on transfer**. **Validate** again, then **Validate** in the window.
- Expected: both times the window lists only B (900 / 1,000, backorder 100). After Stay: not Done, no message. Then: one backorder with B 100 only, and the message names A.

### FT-BAR-03 Nothing entered on a line
Requirements: BAR-03
- Steps: order A and B. Receive A 998 only, **Validate**, **Validate**.
- Expected: the window lists only B (0 / 1,000). Backorder with B 1,000. A is closed.

### FT-BAR-04 Short and too much together
Requirements: BAR-02, BAR-09
- Steps: order A and B. Receive A 998, B 1,080, **Validate**, **Go back**. **Validate** again, give a reason, **Continue**.
- Expected: no backorder window. **Outside the limits** lists B only. After Go back: not Done, no message. After Continue: Done, no backorder, message names A once.

### FT-BAR-05 Without a rule, as before
Requirements: BAR-05
- Steps: product C with no rule and no company default. Order 1,000, receive 998, **Validate**.
- Expected: **Incomplete Transfer** with backorder 2. No tolerance message.

### FT-BAR-06 Delivery and internal transfer unchanged
Requirements: BAR-05
- Steps: with stock of A, create a delivery of 1,000 (**Inventory > Operations > Deliveries**) and an internal transfer of 1,000 (turn on **Storage Locations** first). Process 998 of each in Barcode (scan the source location first if the screen asks for it), **Validate**.
- Expected: the usual window with backorder 2, then a backorder. No tolerance message.

### FT-BAR-07 User without Purchase rights
Requirements: BAR-06
- Steps: log in as Warehouse Worker and repeat FT-BAR-02 (order made by you).
- Expected: the same result, no access error.

### FT-BAR-08 Connection lost
Requirements: BAR-07
- Steps: receive A 998 and wait until the line is saved. In the browser's developer tools set the network to Offline, **Validate**. Go online, **Validate** again.
- Expected: offline: the buttons are grey, no window, receipt not Done. Online: as FT-BAR-01.

### FT-BAR-09 Leave the screen and come back
Requirements: BAR-02
- Use a user with Purchase rights: Odoo 20 itself needs them to leave the screen with an open quantity.
- Steps: receive A 998, leave with the back arrow, open the receipt again, **Validate**.
- Expected: two lines show (998 and 2). No window. Done with 998, no backorder, message names A.

### FT-BAR-10 Batch of two receipts
Requirements: BAR-08
- Setup: turn on **Batch, Wave & Cluster Transfers** in **Inventory > Configuration > Settings**. Order A, confirm; order B, confirm. In **Inventory > Operations > Receipts** select both, **Actions > Add to batch**, confirm the batch.
- Steps: in **Barcode**, scan or type the name of the batch, receive A 998, B 900, **Validate**, **Validate**.
- Expected: the window lists only B. One backorder for B 100. A closed, message names A.

### FT-BAR-11 Operation type Always and Never
Requirements: BAR-02
- Steps: set **Create Backorder** = Always. Receive A 998 and B 900, **Validate**, then **Validate** in the window. Repeat with new receipts and Never. Set it back to Ask.
- Expected: the window lists only B. Always: backorder with B 100 only. Never: no backorder. A closed, message names A.

### FT-BAR-12 Signature or quality check still comes
Requirements: BAR-02
- Setup: **Quality** installed, a quality check point on Receipts for A.
- Steps: order A, receive 998, **Validate**.
- Expected: no backorder window. The quality check is still asked. After passing it and validating: Done, no backorder.
