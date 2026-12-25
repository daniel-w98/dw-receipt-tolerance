# Receipt tolerance: test report

Date: 25 December 2026. Odoo 20.0, Community and Enterprise. Module version 20.0.1.1.0 of Receipt Tolerance and Stock Tolerance Rules.

**Result: the automatic tests have 0 failures.**

## Automatic tests

Every run is a new database: install, then the module tests.

| Module | Tests | Community | Community, many apps | Enterprise, many apps |
|---|---|---|---|---|
| `dnw_stock_tolerance` | 9 | 0 failures | 0 failures | 0 failures |
| `dnw_purchase_tolerance` | 120 | 0 failures | 0 failures | 0 failures |

"Many apps" is Sales, Purchase, Inventory, Accounting, Manufacturing, Subcontracting, Landed Costs, Dropshipping, Repair, Maintenance, Point of Sale, employees at the till and Projects.

The Barcode module has [its own report](barcode-test-report.md).

## Screens

Demo databases, one Community and one Enterprise, in a desktop browser.

| Check | Community | Enterprise |
|---|---|---|
| Receipt Differences: table by vendor and list | No errors | No errors |
| Button from the list to the purchase order | No errors | No errors |
| Accepted Outside Limits, and its receipt with user, date and reason | No errors | No errors |
| Order columns Over % and Under %, closing 998 of 1,000 | Pass | Pass |
| Warning window as a warehouse user | Pass | Pass |
| Block message | Pass | Pass |
| Unordered products | Pass | Pass |
| Tolerance rule, product Purchase tab, settings | Pass | Pass |

## Bugs found before

On Odoo 19, quality assurance found 11 bugs, among them: an access error for a purchase user without Inventory rights, a closing note while another receipt was still open, extra rights from a warning window made by a remote call, and exactly the ordered quantity in dozens being blocked. All were fixed there. The Odoo 20 code is a port of that fixed code.

## Known limits

- Without the bridge module, the Enterprise Barcode screen announces a backorder for a line that is short within tolerance, although none is made.
- Odoo stores move quantities in the product unit with 2 decimals. With a large product unit such as tonnes, set more decimals in "Product Unit".
- With Unordered Products on Allow, Odoo 20 lets a warehouse user receive a product that was not ordered, after it asks about moves with no demand.
- Deliveries, internal transfers, vendor bills and kit lines are not checked.
- Orders approved before the installation have no limits.

The full list is in the module README.

## Install, update and uninstall

On Community: installed alone, updated, uninstalled and installed again without errors. A comparison of tables, fields, views, menus and scheduled actions before and after showed no leftovers. The barcode module was tested the same way on Enterprise.

## Not tested on Odoo 20

- Speed. The figures for Odoo 19 are not repeated here.
- Upgrade from Odoo 19 to Odoo 20 of a database with data.
- A real barcode scanner or a phone.
- The long scripted checks of Odoo 19: the comparison of the count of earlier receipts with Odoo's received quantity, and the script cases QA-TOL-24, 30, 40 and 41.
