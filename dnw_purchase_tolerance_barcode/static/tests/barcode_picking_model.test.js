/** @odoo-module **/

import { BackorderDialog } from "@stock_barcode/components/backorder_dialog";
import BarcodePickingModel from "@stock_barcode/models/barcode_picking_model";
import { nextTick } from "@web/../tests/helpers/utils";

/** A Barcode model on two lines of 1,000 with 998 and 900 entered, without a screen. */
function makeModel(assert, { closedIds, pickingType = "incoming", state = "done" }) {
    const model = Object.create(BarcodePickingModel.prototype);
    const line = (moveId, qtyDone, name) => ({
        virtual_id: moveId,
        move_id: moveId,
        qty_done: qtyDone,
        reserved_uom_qty: 1000,
        product_id: { id: moveId, display_name: name },
    });
    const dialogs = [];
    Object.assign(model, {
        resModel: "stock.picking",
        resId: 7,
        record: { id: 7, picking_type_code: pickingType, state: "assigned" },
        config: { create_backorder: "ask" },
        currentState: { lines: [line(1, 998, "A"), line(2, 900, "B")] },
        groups: {},
        showBackOrderDialog: true,
        validateContext: {},
        validateMethod: "button_validate",
        validateMessage: "Validated",
        dialogService: { add: (component, props) => dialogs.push({ component, props }) },
        orm: {
            call: async (resModel, method) => {
                assert.step(method);
                return method === "dnw_get_barcode_closed_move_ids" ? closedIds : true;
            },
            read: async () => [{ state }],
            searchRead: async () => [],
        },
        save: async () => {},
        _setUser: async () => {},
        trigger: () => {},
        // grouping the screen lines needs a screen; these lines are not grouped
        _getParentLine: () => undefined,
        notification: (message) => assert.step(String(message)),
    });
    return { model, dialogs };
}

QUnit.module("dnw_purchase_tolerance_barcode");

QUnit.test("all short lines close: no window, a message after validation", async (assert) => {
    const { model, dialogs } = makeModel(assert, { closedIds: [1, 2] });
    await model._validate();
    assert.strictEqual(dialogs.length, 0);
    assert.strictEqual(model.showBackOrderDialog, true);
    assert.verifySteps([
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
        "Validated",
        "Closed within tolerance, no backorder for: A, B.",
    ]);
});

QUnit.test("some lines close: the window lists only the others", async (assert) => {
    const { model, dialogs } = makeModel(assert, { closedIds: [1] });
    await model._validate();
    assert.strictEqual(dialogs[0].component, BackorderDialog);
    assert.deepEqual(dialogs[0].props.uncompletedLines.map((line) => line.move_id), [2]);
    assert.verifySteps(["dnw_get_barcode_closed_move_ids"]);
    await dialogs[0].props.onApply();
    assert.verifySteps([
        "button_validate",
        "Validated",
        "Closed within tolerance, no backorder for: A.",
    ]);
});

/** Which lines stay in the window, and which products are named as closed. */
async function getBackorder(assert, closedIds, lines) {
    const { model } = makeModel(assert, { closedIds });
    const kept = await model._dnwGetBackorderLines(lines);
    assert.verifySteps(["dnw_get_barcode_closed_move_ids"]);
    return { kept: kept.length, named: [...model.dnwClosedProducts] };
}

const subline = (move_id, qty_done, reserved_uom_qty = 500) => ({
    move_id,
    qty_done,
    reserved_uom_qty,
});

QUnit.test("a grouped line stays unless all its short moves close", async (assert) => {
    const product_id = { display_name: "A" };
    const group = (...lines) => [{ product_id, lines }];
    assert.deepEqual(await getBackorder(assert, [1], group(subline(1, 499), subline(2, 400))), {
        kept: 1,
        named: [],
    });
    // move 2 is complete, so it is not among the closed ones
    assert.deepEqual(await getBackorder(assert, [1], group(subline(1, 499), subline(2, 500))), {
        kept: 0,
        named: ["A"],
    });
    // move 2 is complete with a second lot, which has no reserved quantity
    const lots = group(subline(1, 499), subline(2, 300), subline(2, 200, false));
    assert.deepEqual(await getBackorder(assert, [1], lots), { kept: 0, named: ["A"] });
});

QUnit.test("a product that also gets a backorder is not named as closed", async (assert) => {
    const product_id = { display_name: "A" };
    const lines = [subline(1, 499), subline(2, 400)].map((line) => ({ ...line, product_id }));
    assert.deepEqual(await getBackorder(assert, [1], lines), { kept: 1, named: [] });
});

QUnit.test("a second press after validation does nothing", async (assert) => {
    const { model, dialogs } = makeModel(assert, { closedIds: [1, 2] });
    // the Quality app does not wait for this method
    model._closeValidate = function (ev) {
        BarcodePickingModel.prototype._closeValidate.call(this, ev);
    };
    await model._validate();
    await model._validate();
    assert.strictEqual(dialogs.length, 0);
    await nextTick();
    assert.verifySteps([
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
        "Validated",
        "Closed within tolerance, no backorder for: A, B.",
    ]);
});

QUnit.test("validation that did not finish can be tried again", async (assert) => {
    const { model } = makeModel(assert, { closedIds: [1, 2], state: "assigned" });
    await model._validate();
    await model._validate();
    assert.verifySteps([
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
    ]);
});

QUnit.test("a delivery is not asked about", async (assert) => {
    const { model, dialogs } = makeModel(assert, { closedIds: [1, 2], pickingType: "outgoing" });
    await model._validate();
    assert.strictEqual(dialogs[0].props.uncompletedLines.length, 2);
    assert.verifySteps([]);
});
