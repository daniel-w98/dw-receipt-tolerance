# Stock Tolerance Rules

Rules for how much more or less than ordered is accepted. Odoo 19, Community and Enterprise.

This is the base module. It does not change any transfer by itself. To check receipts, install
[Receipt Tolerance](../dnw_purchase_tolerance), which installs this module too.

## What it adds

- Tolerance rules: name, Allowed Over (%), Allowed Under (%), action (Allow, Warn, Block), company.
- The list under **Inventory > Configuration > Tolerance Rules**.
- The permission **Pass tolerance limits**.
- The window **Outside the limits**, which asks for a reason and writes it in the history.
- Who accepted a transfer outside the limits, when and why: three fields on the transfer, and the list
  **Inventory > Reporting > Accepted Outside Limits** for Inventory administrators.

## Install

Copy `dnw_stock_tolerance` and `dnw_purchase_tolerance` to your addons path, restart Odoo,
update the apps list and install **Receipt Tolerance**. The only dependency of this
module is Inventory (`stock`).

## Set up in 5 steps

1. Install Receipt Tolerance.
2. Open **Inventory > Configuration > Tolerance Rules** and click **New**.
3. Enter a name, for example "Steel 5%", with over 5, under 0.5 and action Warn.
4. Give **Pass tolerance limits** to the people who may pass a block.
5. Choose the rule on a product, category, vendor or in the Purchase settings.

## Example: 1,000 kg

With over 5, under 0.5 and action Warn, on an order of 1,000 kg: a total of 1,050 kg is
accepted, and 1,080 kg opens the window. What happens with a shortage is described in the
README of Receipt Tolerance.

## Permissions

| Who | Rules |
|---|---|
| Inventory user | Read |
| Inventory administrator | Read, create, change, delete |

Each user sees rules of their companies and rules without a company.

**Pass tolerance limits** is found on the user under Supply Chain, **Tolerance Limits**.
Inventory administrators have it by default.

## Technical notes

- Models: `dnw.stock.tolerance`, `dnw.stock.tolerance.warning`, `dnw.stock.tolerance.warning.line`.
- Extended methods: `stock.picking._pre_action_done_hook`, `stock.move._action_done`.
- A flow module adds its own checks in `stock.move._dnw_get_problems`.
- A block is passed only with the permission and a reason that is stored on the server.
  The context key `dnw_skip_tolerance` must name such a window of the same user, also for a
  Warn. Only a direct `_action_done` call from code passes a Warn. Users cannot create the
  window; they only write the reason in it.

- `dnw_accept_user_id`, `dnw_accept_date` and `dnw_accept_reason` on `stock.picking` are written by the
  window only. Users and imports cannot change them.

## Tests

```
odoo-bin -d TEST_DATABASE -i dnw_stock_tolerance --test-tags /dnw_stock_tolerance --stop-after-init
```

## Support and licence

[hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev), https://danielwidjojo.dev

LGPL-3. Author: Daniel Widjojo.
