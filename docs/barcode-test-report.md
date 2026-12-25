# Receipt Tolerance Barcode: test plan and report

Date: 25 December 2026. Odoo 20.0 Enterprise, module 20.0.1.0.0.

**Result: all automatic tests pass, and 11 of 12 screen cases pass. One was not tested.**

## Test plan and results

Screens: desktop browser. Rule: over 5, under 0.5, Warn; 1,000 ordered unless stated. The steps are in [barcode-functional-tests.md](barcode-functional-tests.md).

| Case | Checked | Result on Odoo 20 |
|---|---|---|
| FT-BAR-01 | All short lines close | Pass |
| FT-BAR-02 | A line outside tolerance is still asked | Pass |
| FT-BAR-03 | Nothing entered on a line | Pass |
| FT-BAR-04 | Short and too much together | Pass |
| FT-BAR-05 | Without a rule | Pass |
| FT-BAR-06 | Delivery and internal transfer | Pass |
| FT-BAR-07 | User without Purchase rights | Pass |
| FT-BAR-08 | Connection lost | Pass |
| FT-BAR-09 | Leave the screen and come back | Pass |
| FT-BAR-10 | Batch of two receipts | Pass |
| FT-BAR-11 | Operation type Always and Never | Pass |
| FT-BAR-12 | Signature or quality check | Not tested, Quality was not installed |

## Automatic tests

Every run is a new database: install, then the module tests.

| Database | Tests of the bridge | Result |
|---|---|---|
| Enterprise | 15 | 0 failures |
| Enterprise, many apps | 15 | 0 failures |

The 7 Hoot unit tests of the screen part pass on Odoo 20 Enterprise. They ran in a browser on `/web/tests`, because the test image has no `websocket-client`.

## Known limits

- Odoo 20 itself needs purchase rights to leave the Barcode screen with an open quantity, also without this module.

Seen on Odoo 19, not tried again on Odoo 20:

- After **Stay on transfer** and then a reload or a closed tab, a backorder is made without a question. Plain Odoo does the same with saved quantities.
- With two lots on one line Odoo may show no window, so there is no message.

## Not tested

A real scanner or phone, touch, signature, quality check, dropship, packages, batch after a reload.
