# Receipt Tolerance Barcode: test plan and report

Date: 24 December 2026. Odoo 19.0 Enterprise, module 19.0.1.0.0.

**Result: bugs 1, 2 and 3 are fixed, confirmed on the screen. No serious bug is open.** Bugs 4 and 5 are known limits in the README. FT-BAR-12 was not run.

## Test plan and results

Screens: Chromium at 390 px, some at 1280 px. Rule: over 5, under 0.5, Warn; 1,000 ordered unless stated. "Checked" means the window and message were compared with the receipt after validation. "Again" marks the cases repeated on the fixed code.

| Case | Checked | Result |
|---|---|---|
| FT-BAR-01, 02, 04, 06, 10 | Again | Pass |
| FT-BAR-03, 05, 07, 08, 09, 11 | Nothing entered, no rule, no Purchase rights, connection lost, leave and return, Always and Never | Pass (11: no message, known limit) |
| FT-BAR-12 | Signature or quality check | Not run: Quality not installed; signature is for deliveries |
| Also: table rows | A 900 with B 1,080; nothing entered at all | Pass |
| Double press, again | Double click: all close (5), everything complete, never edited, batch (2), ending in the warning window; second tap on a slow connection | Pass. A complete receipt is sent twice, with no error: Odoo's behaviour |
| Batch, lot product, two order lines, again | 1,000 + 998; 999 and 1 unsaved in a second lot + 998 | Pass: no window |
| Two order lines, one product, again | 998 + 900 | Pass: window for 900, no "closed" message |
| Batch, Group batch lines, again | Two receipts, 998 + complete | Pass |
| Lots and serials | Two lots on one line, again; 199 of 200 serials typed | Closes correctly; two lots give no message (limit) |
| Other unit, again | 100 dozens, 1,195 of 1,200 units, **Validate** in the window | Pass, message shown |
| Stay, correct, Validate, again | 900 to 1,000; 900 to 999; two lines, 900 to 996 | Pass |
| Blocked line, again | Warehouse user: blocked, corrected, validated | Pass, screen not locked |
| Scanning | Product and lot barcodes typed | Pass |
| Uninstall, in a test copy | Screen script and server method gone, a short receipt still makes a backorder | Pass |

## Automatic tests

| Run | Result |
|---|---|
| Enterprise, the three tolerance modules, on the fixed code | 112 passed, 0 failed |
| Hoot unit tests of the bridge, on the final code | 7 passed |
| Community, both tolerance modules with the bridge asked for | 94 passed. The bridge is skipped: `stock_barcode` is missing (Odoo logs an error line) |

The Hoot tests use a model without a screen. After the QA run, the double press check was changed to read the status of the transfer, because the Barcode script of the Quality app does not wait for this module. It was tested again: 7 Hoot tests, 112 server tests and four double clicks on the real screen, one receipt each, all closed without a window or a backorder. The Quality app itself was not installed.

## Bugs

| Bug | Level | Status |
|---|---|---|
| 1. A double click left a false **Incomplete Transfer** window after Done, and its **Validate** gave an error | Major | Fixed, confirmed |
| 2. Batch, lot product on two order lines: a backorder was announced and none made | Major | Fixed, confirmed |
| 3. The message named a product that also got a backorder | Medium | Fixed, confirmed |
| 4. After **Stay on transfer** and a reload or closed tab, a backorder is made without a question. Reported by marketing | Minor | Not changed, in the README |
| 5. Two lots on one line: Odoo shows no window, so no message | Minor | Odoo's behaviour, in the README |

**Bug 4 in detail.** Plain Odoo does the same with saved quantities: the reserved quantity lives only in the browser. With unsaved (scanned) quantities plain Odoo loses them and then receives the full order; the module keeps them. Leaving with the Back arrow is correct with and without the module. "Plain Odoo" was the same database with the module's screen step switched off in the served script.

**Also seen, Odoo's behaviour.** Two lots 500 + 400 on one line: Odoo counts the second lot twice, shows no window and makes the backorder. A double press with a line outside tolerance opens two windows.

**To watch.** With Quality installed, Odoo's quality script does not wait for the step that marks the transfer done, so bug 1 might return. Seen in the code, not run.

## Not tested

A real scanner or phone (only the width was emulated), touch, signature, quality check, dropship, packages, batch after a reload. In batch, lot and serial cases most quantities were set through the screen's model calls, not by hand.

## Test data

All records are named "QA BAR". Open ones are cancelled; products, users, vendor, rules, operation types and the location are archived; their stock is set to 0. Validated receipts remain in history.
