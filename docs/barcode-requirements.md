# Receipt tolerance in Barcode: requirements

Odoo 20 Enterprise, Barcode app. New module `dnw_purchase_tolerance_barcode`, name **Receipt Tolerance Barcode**.

## Problem

Ordered 1,000, entered 998, allowed under 0.5%. Barcode shows **Incomplete Transfer** with "Backorder 2". The server then closes the line and makes no backorder. The screen says the opposite of what happens. The Barcode screen works out this question in the browser and does not ask the server.

**Goal:** Barcode asks about a backorder only for lines that will really get one, and says which lines closed.

## Requirements

**BAR-01 Bridge module** (must). Depends on `dnw_purchase_tolerance` and `stock_barcode`, `auto_install`, LGPL-3, no copied Enterprise code. The two main modules are not changed. Without Barcode it does not install.

**BAR-02 All short lines close** (must). No **Incomplete Transfer** window. Validation goes on as usual (signature, tolerance window, quality checks), then no backorder.

**BAR-03 Some lines close** (must). The window stays, with Odoo's own text and buttons. It lists only the lines that will not close. **Validate** and **Stay on transfer** work as in Odoo.

**BAR-04 Same rule as the server** (must). The server decides which moves close, with the same methods as validation. The browser does no tolerance arithmetic. It asks after saving the quantities, and only when Odoo is about to show the window.

**BAR-05 Other transfers unchanged** (must). Operation types other than receipts and dropship (delivery, internal, manufacturing) get no extra call and behave exactly as in Odoo. So do receipts with no line to close (no rule, billed on ordered quantity, goods still expected elsewhere).

**BAR-06 No Purchase rights** (must). A warehouse user gets the same result, with no access error from this module. Odoo 20 itself needs purchase rights to leave the screen with an open quantity. The call returns only move ids of transfers the user can read.

**BAR-07 Failed call** (must). If saving or asking fails, Odoo's normal error shows and nothing is validated. No window with wrong figures is shown. Pressing **Validate** again works.

**BAR-08 Batch transfers** (must). BAR-02 to BAR-07 also apply to a batch of receipts, when batch transfers are turned on. In Odoo 20 they are part of Inventory and Barcode.

**BAR-09 Say that it closed** (should). After the transfer is really Done, show once, in addition to Odoo's message:
`Closed within tolerance, no backorder for: {products}.`
`{products}` = product names of the lines left out of the window, each once, separated by ", ". Nothing is shown after **Go back** or **Stay on transfer**.

## Behaviour

| Receipt (under 0.5%, over 5%, ordered 1,000 each) | Window | Result |
|---|---|---|
| A 998 | None | A closed, message |
| A 998, B 900 | Lists B only | **Validate**: A closed, B backorder 100 |
| A 998, B nothing entered | Lists B only (0 done) | A closed, B backorder 1,000 |
| A 998, B 1,080 (Warn) | None, then **Outside the limits** | **Continue**: done, A closed. **Go back**: not done, no message |
| A 900, B 1,080 (Warn) | Lists A, then **Outside the limits** | A backorder 100 |
| Nothing entered at all | None | As Odoo: everything received |
| A 998, B 900, operation type **Always** or **Never** | Lists B only | A closed, message. **Always**: B backorder 100. **Never**: no backorder |

## Decisions

| Question | Choice | Reason |
|---|---|---|
| Enterprise dependency, although TEAM.md says free apps only | Allowed for this bridge only | Installs only where Barcode is present |
| Where to tell the worker | A notification after validation | Smallest; no change to Odoo's window |
| Connection lost | Error, no fallback to Odoo's own list | The list could be wrong |
| Receipt in a batch with nothing entered | Its lines stay listed | Odoo removes it from the batch; it is not closed |

## Limits

- Batch with **Group batch lines**: one screen line can cover several moves. It is left out only if all its short moves close. If not, it stays with Odoo's totals, which include the closed part.
- A transfer of type Internal is not asked about, even if it starts in a transit location and counts for a purchase order.
- Seen in the code, not run: with two or more lots on one line, Odoo may count a quantity twice and show no window. This is Odoo's behaviour and is not changed.
- Odoo 20 itself needs purchase rights to leave the Barcode screen with an open quantity, also without this module.
- A real scanner and a phone are not tested.

## Notes for the developer

Enterprise paths are under `stock_barcode/static/src/`. Read only.

1. Server, `stock.picking`, public method such as `dnw_get_barcode_closed_move_ids()`:
   `self.check_access('read')`; take pickings not done or cancelled that have any picked move (as `stock.picking.batch.action_done` skips empty ones); `moves = pickings.move_ids`; return `moves._dnw_get_moves_to_close(moves._dnw_get_lines_to_close()).ids`. Both methods already use `sudo()` where needed. Do not use the `_check_backorder` result.
2. Client, `patch(BarcodePickingModel.prototype)` from `models/barcode_picking_model.js`, override `_validate()`. The batch model inherits it. Assets: `web.assets_backend`.
3. Call `super._validate()` with `this.dialogService` wrapped for that call only (restore in `finally`). Only `add(BackorderDialog, props)` is held back, and only when `this.record.picking_type_code` is `incoming` or `dropship`. Guards such as "destination must be scanned" have then already run on the untouched state.
4. If it was held back: `await this.save()`; ids of pickings = `this.resModel === "stock.picking.batch" ? this.record.picking_ids : [this.resId]`; call the method. An entry of `uncompletedLines` goes away if the `move_id` of each of its reserved lines (`line.lines` when grouped) is in the ids. Lines without a reserved quantity cannot backorder and may have no `move_id` yet.
5. Entries left: real `add` with the filtered list. None left: set `this.showBackOrderDialog = false` and run the original `_validate` again (restore the flag after). Do not call `onApply` directly: that skips the signature and return steps. Call `_validate`, not `validate` (action mutex).
6. BAR-09: keep the removed product names (reset at each `_validate`), and override `_closeValidate`; show only if the record is `done`. Read the state before calling `super`, which leaves the screen. `stock_barcode_quality_control` patches the same method.
7. Leaving the screen before validating shows two lines, 998 and 2, when it is opened again. Tried: they are two detailed lines of one move, so nothing is cancelled. The server also handles two moves for one order line (automatic test).
8. `auto_install` may not trigger on a database where both apps are already installed: install it from **Apps** then. State this in the README.
9. Follow-up outside this module: the "known limit" text in README, `requirements.md`, `user-guide.md` and `test-report.md` must then be updated.
