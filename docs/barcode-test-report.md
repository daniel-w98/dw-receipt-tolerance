# Receipt Tolerance Barcode: test report for Odoo 18

Date: 25 December 2026. Odoo 18.0 Enterprise, module 18.0.1.0.0.

**Result: no functional bug is open.**

## Automatic tests

| Run | Result |
|---|---|
| Server tests of the bridge, Enterprise | 13 passed, 0 failed |
| Hoot unit tests of the screen script, run in a browser | 7 passed |

The unit tests use a model without a screen.

## Screens

Browser window of 390 px, rule over 5, under 0.5, Warn. 1,000 ordered unless stated.

| Case | Result |
|---|---|
| 998 of 1,000: no window, the message names the product, no backorder | Pass |
| 998 and 900: the window lists only the second line, the message names the first | Pass |
| **Stay on transfer**, correct 900 to 999, **Validate**: no window | Pass |
| Double click on **Validate**: one validation | Pass |
| Above the limit with Warn: **Go back**, **Continue**, notes on the documents | Pass |
| Above the limit with Block, as a warehouse user | Pass |
| Complete receipt, and a line with nothing entered | Pass |
| Batch of two receipts | Pass |
| Leave the screen and come back | The line within tolerance closes, but there is no message. See below |

**Leave and come back.** Odoo 18 then shows 998 of 998, so it opens no window. A line of 900 gets its backorder without a question. Odoo does the same without a rule.

## Not tested

A real scanner or phone (only the width was emulated), touch, signature, quality check, lost connection, dropship, packages.
