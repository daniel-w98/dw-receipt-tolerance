# Receipt tolerance: test report for Odoo 17

Date: 25 December 2026. Odoo 17.0, Community and Enterprise. Module version 17.0.1.0.0.

**Result: no functional bug is open.** The modules were ported from the Odoo 19 version. All automatic tests and the screens were run again on Odoo 17. The Barcode module has [its own report](barcode-test-report.md).

## Automatic tests

| Database | Tests | Passed | Failed | Skipped |
|---|---|---|---|---|
| Community with related apps | 100 | 98 | 0 | 2 |
| Enterprise with related apps | 100 | 96 | 0 | 4 |
| Only what the modules need | 100 | 92 | 0 | 8 |

A skipped test needs an app that this database does not have, or checks a user that the Quality app refuses.

## Screens

Tested on the real screens with test orders (browser scripts, pictures checked), on Community and on Enterprise:

- rules, rule order (product, category, vendor, company), limits on the order;
- closing 998 of 1,000, the normal backorder question for 994, the warning window for 1,080 with **Go back** and **Continue**, the notes on receipt and order;
- blocking as a warehouse user, and passing the limit with the permission;
- two receipts in parts, a second line for the same product, unordered products, an order in dozens;
- a return that is received again, and locked orders;
- a batch of receipts, settings, the user form, and a 420 px wide window.
- a two step receipt, with the next transfer as described under Known limits.

Uninstalling leaves no fields, views, groups or data behind, and Odoo asks its backorder question again. Checked on both editions.

## Points found, not changed

- When two receipts of a batch are above the limit, the lines of the warning window name the product, not the receipt.
- The **Reason** box of the warning window has no visible border until you click it. This is the style of Odoo 17.

## Known limits

- Odoo stores move quantities in the product unit with 2 decimals. With a large product unit such as tonnes, set more decimals in "Product Unit of Measure".
- Deliveries, internal transfers, vendor bills and kit lines are not checked.
- Orders approved before the installation have no limits.
- With two or three step receipts, Odoo 17 has already made the next transfers for the full quantity. Choose **No Backorder** there, as without the module.

The full list is in the module README.

## Not tested

- A real barcode scanner or a phone.
- Point of Sale (by reading the code it is not checked), landed costs, intercompany, two users at the same moment.
- On the screens: kits, buy to order, two companies, operation type Always. Automatic tests cover them where the apps are installed.
- Upgrade of a database from another Odoo version.

## Version 1.1.0: the two reports

Date: 25 December 2026. Module version 17.0.1.1.0 of Receipt Tolerance and Stock Tolerance Rules.

| Database | Tests | Passed | Failed | Skipped |
|---|---|---|---|---|
| Community with related apps | 126 | 122 | 0 | 4 |
| Enterprise with related apps | 139 | 132 | 0 | 7 |
| Only what the modules need | 126 | 115 | 0 | 11 |

The Enterprise run includes the Barcode module. Passed = tests minus skipped. The new tests cover over, short, open, exact and unordered lines, other units, returns, companies, access rights, and who accepted a receipt.

Screens, Community and Enterprise, with 15 orders of 4 vendors:

- the values were worked out by hand, for example 138 kg over at 1.40 is 193.20 and 19 kg short at 9.20 is 174.80;
- table by vendor, list, button to the order, list of accepted receipts, and the fields on the receipt;
- the order that still waits for 120 kg is not counted as short.

Also checked: upgrade from 1.0.0, uninstall, and a table of 20,000 lines (0.2 to 0.4 seconds).

Not tested: right to left languages, and a real company database.
