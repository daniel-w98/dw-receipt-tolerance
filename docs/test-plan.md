# Receipt tolerance: test plan

Quality assurance for `dnw_stock_tolerance` and `dnw_purchase_tolerance`.

## Scope

In: requirements TOL-01 to TOL-20, access rights, speed with 200 lines, install and uninstall.
Out: deliveries, vendor bills, older Odoo versions.

## Environments

| Name | What it is |
|---|---|
| Community test | New Odoo 20 Community database with only what the modules need |
| Community, many apps | Sales, Purchase, Inventory, Accounting, Manufacturing, Subcontracting, Landed Costs, Dropshipping, Repair, Maintenance, Point of Sale, employees at the till, Projects |
| Enterprise, many apps | The same apps with the Enterprise addons |
| Screens | Demo databases, one Community and one Enterprise, in a desktop browser |

## Test types

- **auto**: Odoo tests in `tests/`. Cases 101 to 130 are in `dnw_purchase_tolerance/tests/test_negative.py`, named `test_qa_tol_<id>_...`. The others are in the developer's tests, including `test_fixes.py`.
- **script**: a script in Odoo shell on a throw-away database.
- **screen**: done by hand in the browser.

## Run the automatic tests

```
odoo-bin -d TEST_DATABASE -i dnw_purchase_tolerance \
  --test-tags /dnw_stock_tolerance,/dnw_purchase_tolerance --stop-after-init
```

Tests of an app that is not installed are skipped.

## Cases

| Id | Requirement | Type | Case | Expected | How |
|---|---|---|---|---|---|
| QA-TOL-01 | TOL-01 | positive | No rule anywhere: shortage and excess | As Odoo | auto |
| QA-TOL-02 | TOL-02 | negative | Limits below 0, under above 100; refused on screen | Refused with the module's text | auto, screen CE |
| QA-TOL-03 | TOL-02 | positive | Rule defaults | Warn, all companies, active | auto |
| QA-TOL-04 | TOL-03 | positive | Order product, category and parent, vendor, company | First rule wins | auto |
| QA-TOL-05 | TOL-03 | negative | Archived rule, rule of another company | Skipped | auto |
| QA-TOL-06 | TOL-04 | positive | Saved on approval, added line, changed product, reapproval, duplicate | As requirement | auto |
| QA-TOL-07 | TOL-04 | edge | Rule changed or deleted after approval | Order keeps its limits | auto |
| QA-TOL-08 | TOL-04 | security | Saved fields written by RPC, nested create, import | Refused | auto |
| QA-TOL-09 | TOL-05 | edge | Dozen ordered, pieces received | Converted correctly | auto |
| QA-TOL-10 | TOL-05 | edge | Only picked quantities count | Unpicked not counted, not lost | auto |
| QA-TOL-11 | TOL-05 | negative | Second line of the same product added by hand | Counted, blocked | auto |
| QA-TOL-12 | TOL-05 | edge | Returned quantity lowers the total | Total is net | auto |
| QA-TOL-13 | TOL-06 | positive | 998 and 995 of 1,000; operation type Always; Split button | Closed / as Odoo | auto |
| QA-TOL-14 | TOL-06 | negative | 994.9 of 1,000; under 0; second short line | Backorder question | auto |
| QA-TOL-15 | TOL-07 | edge | Exactly on the limit, just above, rounding down | 1,050 passes, 1,050.5 does not | auto |
| QA-TOL-16 | TOL-07 | edge | Part receipts and two open transfers added together | Total checked | auto |
| QA-TOL-17 | TOL-08 | positive | Allow, Warn, Block; several receipts together | As requirement | auto |
| QA-TOL-18 | TOL-08 | negative | Go back and empty reason | Nothing changes | auto, screen CE |
| QA-TOL-19 | TOL-09 | security | Block by code; marker True or without permission | Blocked | auto |
| QA-TOL-20 | TOL-10 | positive | Notes on receipt and order, only after validation | Written once | auto |
| QA-TOL-21 | TOL-11 | positive | Unordered Allow, Warn, Block; quantity 0 line | As requirement | auto |
| QA-TOL-22 | TOL-12 | edge | Kit complete and partial | As Odoo | auto |
| QA-TOL-23 | TOL-13 | positive | Two steps, transit vendor, dropship, subcontracting, receipt without order | As requirement | auto |
| QA-TOL-24 | TOL-13 | edge | Subcontracting closed short: manufacturing order and components | Done at 998, nothing left open | script |
| QA-TOL-25 | TOL-14 | negative | Billed on ordered quantity | Never closed; excess still checked | auto |
| QA-TOL-26 | TOL-15 | positive | Make to order, linked delivery; pick then ship | Note on the linked transfer | auto, script |
| QA-TOL-27 | TOL-16 | security | Inventory and purchase users read, managers edit, company record rule | As requirement | auto |
| QA-TOL-28 | TOL-17 | edge | Order of company B while company A is open | Company B's limits | auto |
| QA-TOL-29 | TOL-18 | upgrade | Uninstall with an open order and a closed receipt | No tables, columns, views left; history stays; Odoo behaviour | script |
| QA-TOL-30 | TOL-01 | upgrade | Install on a database with open receipts | No rule, no limits on old orders, as Odoo | script |
| QA-TOL-31 | TOL-06, TOL-10 | positive | Screen: order 1,000, receive 998 | Columns 5 / 0.5, no question, note | screen |
| QA-TOL-32 | TOL-08 | positive | Screen: warn window as warehouse user, Go back, Continue | Window, note with name and reason | screen CE |
| QA-TOL-33 | TOL-08, TOL-09 | negative | Screen: block message as warehouse user, then 1,050 | Error text, nothing received | screen CE |
| QA-TOL-34 | TOL-11 | negative | Screen: unordered product, Block then Warn | Error, then window | screen CE |
| QA-TOL-35 | TOL-03, TOL-16 | positive | Screen: menus, product, category, vendor, permission on user | Labels as requirements | screen |
| QA-TOL-36 | TOL-08 | edge | Narrow window (420 px): warn window | Usable | screen CE |
| QA-TOL-37 | TOL-06 | positive | Barcode: receive 998 with on-screen buttons, with the bridge module | Line closed, no backorder window | screen EE |
| QA-TOL-38 | TOL-08 | positive | Barcode: 1,080, Go back, Continue | Window, then done | screen EE |
| QA-TOL-39 | TOL-09 | negative | Barcode: block as warehouse user | Error, not validated | screen EE |
| QA-TOL-101 | TOL-06, TOL-08 | edge | Warn window, then Odoo's window, No Backorder | One note each, no backorder | auto |
| QA-TOL-102 | TOL-08 | edge | Batch transfer with two warnings | One window, both done | auto |
| QA-TOL-103 | TOL-06 | edge | Serial numbers, 9 of 10 with 20% under | Closed | auto |
| QA-TOL-104 | TOL-07 | edge | Two lots on one line | Sum checked | auto |
| QA-TOL-105 | TOL-08 | edge | Warn then Odoo's expired lot window | Both, reason asked once | auto |
| QA-TOL-106 | TOL-06 | edge | Putaway rule | Closed, goods on the shelf | auto |
| QA-TOL-107 | TOL-05 | edge | Return with refund, receive again | Net total checked | auto |
| QA-TOL-108 | TOL-07 | edge | Ordered quantity changed after approval | Percentage follows new quantity | auto |
| QA-TOL-109 | TOL-06, TOL-10, TOL-15 | negative | Split receipt, other 2 kg still open | No closing note while the other receipt is open | auto |
| QA-TOL-110 | TOL-03 | edge | Two order lines of one product, different rules | Each line its own | auto |
| QA-TOL-111 | TOL-04 | edge | Order cancelled | Receipt cancelled, no error | auto |
| QA-TOL-112 | TOL-02 | negative | Delete a rule used by product, category, vendor, company | No error, no limits | auto |
| QA-TOL-113 | TOL-09 | security | Old id, other receipts, other user, bad marker types, blank reason | Blocked | auto |
| QA-TOL-114 | TOL-09 | security | Window of another user | Of no use to someone else | auto |
| QA-TOL-115 | TOL-08 | negative | Purchase user without Inventory validates with a warning | Window | auto (database without Sales) |
| QA-TOL-116 | TOL-09 | security | Window created by RPC; context value without a window | Both refused | auto |
| QA-TOL-117 | TOL-10 | security | HTML in the reason | Escaped | auto |
| QA-TOL-118 | TOL-04 | security | Context defaults and import by id | Saved limits unchanged | auto |
| QA-TOL-119 | TOL-16, TOL-17 | security | User allowed only company B | Company B rule applies, no access error | auto |
| QA-TOL-120 | TOL-16 | security | Salesperson opens product, category, vendor with a rule | No access error | auto |
| QA-TOL-121 | TOL-06, TOL-10 | performance | 200 lines, plain, within limit, all closed | One note per document, no big rise in queries | auto |
| QA-TOL-122 | TOL-13 | negative | Scrap, stock count, delivery, internal transfer | Unchanged | auto |
| QA-TOL-123 | TOL-06, TOL-07 | edge | Order in tonnes, receipt in kg | Limits work | auto |
| QA-TOL-124 | TOL-11 | edge | Detailed operation added without a move (as a scan does) | Unordered, blocked | auto |
| QA-TOL-125 | TOL-08 | edge | Barcode context, then the window | Done, backorder for the other line | auto |
| QA-TOL-126 | TOL-06 | edge | Barcode context with no backorder | Closed | auto |
| QA-TOL-127 | TOL-08 | edge | Quality check after a warning | Both, reason asked once | auto |
| QA-TOL-128 | TOL-05, TOL-07 | edge | Order in dozens, product in units, received in two parts (50 + 70, 100 + 20) | Exactly the total: no window, no block, no closing note | auto |
| QA-TOL-129 | TOL-11 | positive | Warehouse user accepts an excess and an unordered product | Line added to the order, ordered 0 | auto |
| QA-TOL-130 | TOL-07, TOL-08 | positive | Purchase user without Inventory receives dozens in two parts | Both accepted, no access error | auto (database without Sales) |
| QA-TOL-40 | TOL-10 | edge | Two receipts of one line validated together, both short | One note on each receipt, naming both | script |
| QA-TOL-41 | TOL-08, TOL-10 | edge | Warn or block with a split receipt; batch of two receipts with two lines each | Right totals, one note per document | script |
