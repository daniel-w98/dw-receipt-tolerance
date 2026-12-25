# Receipt Tolerance Barcode

A bridge between [Receipt Tolerance](../dnw_purchase_tolerance/README.md) and the Barcode app of
Odoo 20. **Barcode is part of Odoo Enterprise.** Without it this module cannot be installed, and
Receipt Tolerance works as before.

Without this module the Barcode screen announces a backorder for a line that is short within
tolerance, although no backorder is made. With it:

- If every short line closes, there is no **Incomplete Transfer** window. A message after
  validation says which products closed.
- If only some close, the window lists the others. The message still names the closed products.
- Deliveries and internal transfers are not changed.

The server decides which moves close, with the same code as validation. The screen asks it only
when Odoo is about to show the window.

## Install

It installs itself when **Receipt Tolerance** and **Barcode** are both installed. If it did not,
for example because both were installed before you added this module, update the apps list and
install **Receipt Tolerance Barcode** from **Apps**.

## Limits

- Batch with **Group batch lines**: a screen line that stands for several moves is left out of the
  window only if all its short moves close. If not, it stays with Odoo's totals, which include the
  closed part.
- A transfer of type Internal is not asked about.
- With two or more lots on one line, Odoo itself may show no window, for example 500 and 498 of
  1,000. The line closes, but there is no message. With 500 and 400 Odoo makes the backorder
  without asking. Seen on Odoo 19, not tried again on Odoo 20.
- After **Stay on transfer** and then a page reload or a closed tab, Barcode shows 900 of 1,000 as
  900 of 900. **Validate** then makes the backorder without asking. Odoo does the same with saved
  quantities. Seen on Odoo 19, not tried again on Odoo 20.
- Odoo 20 itself needs Purchase rights to leave the Barcode screen with an open quantity, also
  without this module. A warehouse user without these rights gets an access error there.
- Tested in a desktop browser only, without a scanner or a phone.

## Tests

```
odoo-bin -d TEST_DATABASE -i dnw_purchase_tolerance_barcode \
  --test-tags /dnw_purchase_tolerance_barcode --stop-after-init
```

The screen part has Odoo unit tests (Hoot). Open `/web/tests?filter=dnw_purchase_tolerance_barcode`
on a test database with the module installed. These unit tests have not been run on Odoo 20.

## Support and licence

hello@danielwidjojo.dev

LGPL-3. Author: Daniel Widjojo.
