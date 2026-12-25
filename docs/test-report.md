# Receipt tolerance: test report

Date: 24 December 2026. Odoo 19.0, Community and Enterprise (`odoo:19.0` image). Module version 19.0.1.0.0, code of commit 257e3fa.

**Result: all 11 bugs found are fixed. The Barcode message is solved by the bridge module `dnw_purchase_tolerance_barcode`, see [its test report](barcode-test-report.md). No bug is open.**

## Test cases

| Edition | Cases | Passed | Failed | Not run |
|---|---|---|---|---|
| Community | 71 | 66 | 0 | 5 |
| Enterprise | 71 | 70 | 0 | 1 |

- Not run on both: QA-TOL-35. The product field and menus were checked, the category, vendor and user screens were not checked again after round 1.
- Not run on Community: the three Barcode cases and the quality check, which need Enterprise.
- The screen cases were run on commit 5dffb18. They were not repeated after the last fix, which changes the count of earlier receipts and the closing notes.

## Automatic tests

| Database | Tests | Passed | Failed | Skipped |
|---|---|---|---|---|
| Community, related apps | 99 | 95 | 0 | 4 |
| Enterprise, related apps | 99 | 96 | 0 | 3 |
| Only what the modules need, Community | 99 | 91 | 0 | 8 |
| Only what the modules need, Enterprise addons | 99 | 91 | 0 | 8 |

99 = 69 developer tests and 30 quality assurance tests. A skipped test needs an app that this database does not have, or a user that plain Odoo refuses when Sales is installed.

## Bugs

| Bug | Level | Status |
|---|---|---|
| 1. A purchase user without Inventory rights got an access error | Major | Fixed |
| 2. Barcode announces a backorder although the line is closed | Major | Solved by the bridge module, see [barcode-test-report.md](barcode-test-report.md) |
| 3. Closing note while another receipt was still open | Major | Fixed |
| 4. A warning window made by a remote call gave extra rights | Minor | Fixed |
| 5. One note for each closed line | Minor | Fixed |
| 6. Limits lost on orders in tonnes | Minor | Fixed |
| 7. Column titles cut off | Minor | Fixed |
| 8. Wrong wording for unordered products | Minor | Fixed |
| 9. Wrong page title and empty reason text | Minor | Fixed |
| 10. Exactly the ordered quantity in dozens was blocked or closed as short | Major | Fixed, confirmed |
| 11. Two receipts closed together: only one got the note | Minor | Fixed, confirmed. Each receipt and the order get the note, which names all receipts |

Round 1 ran 66 cases and found bugs 1 to 9. Round 2 found bugs 10 and 11.

## Count of earlier receipts

When the order unit differs from the product unit, the module counts earlier receipts itself. This count was compared with Odoo's received quantity on both editions. They were equal apart from Odoo's rounding, for:

- dozens in three parts, and tonnes in parts;
- returns with and without refund, a return of a return, and receiving again;
- dropship, and dropship returned to the vendor or to stock;
- subcontracting with a return;
- receipts from a transit location, and two step receipts.

The transit location and the dropship return to stock were set up by a test script, not through a configured route. A kit bought in dozens was received in full as in plain Odoo (the module does not check kits).

## Also checked

- Screens, both editions: order columns, closing 998 of 1,000, the warning window as a warehouse user, the block message, unordered products, a 420 px window, and the product's Purchase tab.
- Barcode, Enterprise: closing, warning and blocking.
- Lots, mixed units, unpicked lines, split receipts, batch of two receipts.
- Install with open receipts, uninstall, subcontracting and make to order, both editions.
- 200 closed lines: 1 note on the order, 2,484 database queries (Community) and 2,486 (Enterprise).

## Known limits

- Without the bridge module, the Enterprise Barcode screen announces a backorder for a line that is short within tolerance, although none is made. The bridge solves this; its limits are in [barcode-test-report.md](barcode-test-report.md).
- Odoo stores move quantities in the product unit with 2 decimals. With a large product unit such as tonnes, set more decimals in "Product Unit".
- With a larger order unit, Odoo's **Received** column stays rounded. Example: 1,000 kg received in three parts on an order of 1 tonne shows 0.99. The module counts 1,000 kg.
- Deliveries, internal transfers, vendor bills and kit lines are not checked.
- Orders approved before the installation have no limits.

The full list is in the module README.

## Observations, not counted as bugs

- A product can be given a rule of another company. It is then skipped with no message.
- If Unordered Products is Allow, a user without Purchase rights gets Odoo's access error for an extra product, also after the warning window. This is documented.

## Not tested

- A real barcode scanner or a phone.
- Point of Sale (by reading the code it is not checked).
- Three step receipts, landed costs, intercompany, two users at the same moment.
- Exchange return with "Update quantities on SO/PO" off.
- Upgrade of a database that holds data of an earlier version.

## Version 1.1.0: the two reports

Date: 25 December 2026. Module version 19.0.1.1.0 of Receipt Tolerance and Stock Tolerance Rules.

| Database | Tests | Passed | Failed | Skipped |
|---|---|---|---|---|
| Community with related apps | 124 | 115 | 0 | 9 |
| Enterprise with related apps | 137 | 128 | 0 | 9 |
| Only what the modules need | 124 | 111 | 0 | 13 |

The Enterprise run includes the Barcode module. Passed = tests minus skipped. The new tests cover over, short, open, exact and unordered lines, other units, returns, companies, access rights, and who accepted a receipt.

Screens, Community and Enterprise, with 15 orders of 4 vendors:

- the values were worked out by hand, for example 138 kg over at 1.40 is 193.20 and 19 kg short at 9.20 is 174.80;
- table by vendor, list, button to the order, list of accepted receipts, and the fields on the receipt;
- the order that still waits for 120 kg is not counted as short.

Also checked: upgrade from 1.0.0, uninstall, and a table of 20,000 lines (0.2 to 0.4 seconds).

Not tested: right to left languages, and a real company database.
