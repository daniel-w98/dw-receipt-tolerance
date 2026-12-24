/** @odoo-module **/

import { BackorderDialog } from "@stock_barcode/components/backorder_dialog";
import BarcodePickingModel from "@stock_barcode/models/barcode_picking_model";

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";

// The batch model inherits from this one.
patch(BarcodePickingModel.prototype, {
    async _validate() {
        if (await this._dnwIsClosed()) {
            return; // second press of a double click
        }
        this.dnwClosedProducts = new Set();
        const dialogService = this.dialogService;
        let backorder;
        if (["incoming", "dropship"].includes(this.record.picking_type_code)) {
            // Hold back Odoo's backorder window, to first ask the server which lines close.
            this.dialogService = {
                ...dialogService,
                add: (component, props, options) => {
                    if (component !== BackorderDialog) {
                        return dialogService.add(component, props, options);
                    }
                    backorder = props;
                },
            };
        }
        let result;
        try {
            result = await super._validate();
        } finally {
            this.dialogService = dialogService;
        }
        if (!backorder) {
            return result;
        }
        const uncompletedLines = await this._dnwGetBackorderLines(backorder.uncompletedLines);
        if (uncompletedLines.length) {
            return dialogService.add(BackorderDialog, { ...backorder, uncompletedLines });
        }
        // Every short line closes: validate as usual, without the window.
        this.showBackOrderDialog = false;
        try {
            return await super._validate();
        } finally {
            this.showBackOrderDialog = true;
        }
    },

    /** The lines that will really get a backorder. Remembers the products of the others. */
    async _dnwGetBackorderLines(lines) {
        await this.save();
        const pickingIds =
            this.resModel === "stock.picking.batch" ? this.record.picking_ids : [this.resId];
        const closedIds = await this.orm.call("stock.picking", "dnw_get_barcode_closed_move_ids", [
            pickingIds,
        ]);
        const closes = (line) => {
            // A grouped line can stand for several moves. Only the short ones can backorder.
            const missing = {};
            for (const { move_id, reserved_uom_qty, qty_done } of line.lines || [line]) {
                missing[move_id] = (missing[move_id] || 0) + reserved_uom_qty - qty_done;
            }
            return Object.keys(missing).every(
                (moveId) => missing[moveId] <= 0 || closedIds.includes(Number(moveId))
            );
        };
        const names = (lines) => lines.map((line) => line.product_id.display_name);
        const backorderLines = lines.filter((line) => !closes(line));
        // A product that closes on one line and not on another is not announced as closed.
        this.dnwClosedProducts = new Set(names(lines.filter(closes)));
        names(backorderLines).forEach((name) => this.dnwClosedProducts.delete(name));
        return backorderLines;
    },

    /** True if the transfer is done and products closed within tolerance. */
    async _dnwIsClosed() {
        if (!this.dnwClosedProducts?.size) {
            return false;
        }
        const [record] = await this.orm.read(this.resModel, [this.resId], ["state"]);
        return record.state === "done";
    },

    async _closeValidate(ev) {
        // Read first: the parent method leaves the screen.
        const closed = await this._dnwIsClosed();
        await super._closeValidate(ev);
        if (closed) {
            const products = [...this.dnwClosedProducts].join(", ");
            this.notification(
                _t("Closed within tolerance, no backorder for: %s.", products),
                { type: "success" }
            );
        }
    },
});
