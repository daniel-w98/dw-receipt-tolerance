import { expect, test } from "@odoo/hoot";
import { tick } from "@odoo/hoot-dom";
import { BackorderDialog } from "@stock_barcode/components/backorder_dialog";
import BarcodePickingModel from "@stock_barcode/models/barcode_picking_model";
import { patchTranslations } from "@web/../tests/web_test_helpers";

/** A Barcode model on two lines of 1,000 with 998 and 900 entered, without a screen. */
function makeModel({ closedIds, pickingType = "incoming", state = "done" }) {
    patchTranslations();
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
        config: { show_backorder_dialog: true, create_backorder: "ask" },
        currentState: { lines: [line(1, 998, "A"), line(2, 900, "B")] },
        groups: {},
        showBackOrderDialog: true,
        validateContext: {},
        validateMethod: "button_validate",
        validateMessage: "Validated",
        dialogService: { add: (component, props) => dialogs.push({ component, props }) },
        orm: {
            call: async (resModel, method) => {
                expect.step(method);
                return method === "dnw_get_barcode_closed_move_ids" ? closedIds : true;
            },
            read: async () => [{ state }],
            searchRead: async () => [],
        },
        save: async () => {},
        _setUser: async () => {},
        trigger: () => {},
        notification: (message) => expect.step(String(message)),
    });
    return { model, dialogs };
}

test("all short lines close: no window, a message after validation", async () => {
    const { model, dialogs } = makeModel({ closedIds: [1, 2] });
    await model._validate();
    expect(dialogs).toHaveLength(0);
    expect(model.showBackOrderDialog).toBe(true);
    expect.verifySteps([
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
        "Validated",
        "Closed within tolerance, no backorder for: A, B.",
    ]);
});

test("some lines close: the window lists only the others", async () => {
    const { model, dialogs } = makeModel({ closedIds: [1] });
    await model._validate();
    expect(dialogs[0].component).toBe(BackorderDialog);
    expect(dialogs[0].props.uncompletedLines.map((line) => line.move_id)).toEqual([2]);
    expect.verifySteps(["dnw_get_barcode_closed_move_ids"]);
    await dialogs[0].props.onApply();
    expect.verifySteps([
        "button_validate",
        "Validated",
        "Closed within tolerance, no backorder for: A.",
    ]);
});

/** Which lines stay in the window, and which products are named as closed. */
async function getBackorder(closedIds, lines) {
    const { model } = makeModel({ closedIds });
    const kept = await model._dnwGetBackorderLines(lines);
    expect.verifySteps(["dnw_get_barcode_closed_move_ids"]);
    return { kept: kept.length, named: [...model.dnwClosedProducts] };
}

const subline = (move_id, qty_done, reserved_uom_qty = 500) => ({
    move_id,
    qty_done,
    reserved_uom_qty,
});

test("a grouped line stays unless all its short moves close", async () => {
    const product_id = { display_name: "A" };
    const group = (...lines) => [{ product_id, lines }];
    expect(await getBackorder([1], group(subline(1, 499), subline(2, 400)))).toEqual({
        kept: 1,
        named: [],
    });
    // move 2 is complete, so it is not among the closed ones
    expect(await getBackorder([1], group(subline(1, 499), subline(2, 500)))).toEqual({
        kept: 0,
        named: ["A"],
    });
    // move 2 is complete with a second lot, which has no reserved quantity
    expect(
        await getBackorder([1], group(subline(1, 499), subline(2, 300), subline(2, 200, false)))
    ).toEqual({ kept: 0, named: ["A"] });
});

test("a product that also gets a backorder is not named as closed", async () => {
    const product_id = { display_name: "A" };
    const lines = [subline(1, 499), subline(2, 400)].map((line) => ({ ...line, product_id }));
    expect(await getBackorder([1], lines)).toEqual({ kept: 1, named: [] });
});

test("a second press after validation does nothing", async () => {
    const { model, dialogs } = makeModel({ closedIds: [1, 2] });
    // the Quality app does not wait for this method
    model._closeValidate = function (ev) {
        BarcodePickingModel.prototype._closeValidate.call(this, ev);
    };
    await model._validate();
    await model._validate();
    expect(dialogs).toHaveLength(0);
    await tick();
    expect.verifySteps([
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
        "Validated",
        "Closed within tolerance, no backorder for: A, B.",
    ]);
});

test("validation that did not finish can be tried again", async () => {
    const { model } = makeModel({ closedIds: [1, 2], state: "assigned" });
    await model._validate();
    await model._validate();
    expect.verifySteps([
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
        "dnw_get_barcode_closed_move_ids",
        "button_validate",
    ]);
});

test("a delivery is not asked about", async () => {
    const { model, dialogs } = makeModel({ closedIds: [1, 2], pickingType: "outgoing" });
    await model._validate();
    expect(dialogs[0].props.uncompletedLines).toHaveLength(2);
    expect.verifySteps([]);
});
