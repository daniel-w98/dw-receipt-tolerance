# Receipt Tolerance for Odoo 17

Set once how much difference is acceptable on a purchase receipt. Small shortages close without a backorder. Too much asks for a reason or is blocked. Free and open source, for Community and Enterprise.

![A receipt above the limit asks for a reason](dnw_purchase_tolerance/static/description/cover_screenshot.png)

**Example:** 1,000 kg ordered, with a rule of 5% over, 0.5% under and action Warn.

| Received in total | Result |
|---|---|
| 994 kg | As Odoo: backorder question |
| 998 kg | Closed. No question, no backorder |
| 1,050 kg | Accepted |
| 1,080 kg | Window asks for a reason |

## Reports

**Receipt Differences** shows what each vendor delivered over or short, in quantity, percent and value. **Accepted Outside Limits** shows who accepted a receipt outside the limits, when and why.

![Receipt differences by vendor](dnw_purchase_tolerance/static/description/07_receipt_differences_ce.png)

## Modules

| Module | What it does |
|---|---|
| [Receipt Tolerance](dnw_purchase_tolerance) | The module to install |
| [Stock Tolerance Rules](dnw_stock_tolerance) | The rules, permission and warning window behind it. Installs with it and does nothing alone |
| [Receipt Tolerance Barcode](dnw_purchase_tolerance_barcode) | For Odoo Enterprise: Barcode asks about a backorder only for lines that will get one. Installs itself when the Barcode app is there |

## Install

1. Download this repository, branch `17.0`, and add its folder to `addons_path`.
2. Restart Odoo. Turn on developer mode and choose **Apps > Update Apps List**.
3. Remove the **Apps** filter, search for **Receipt Tolerance** and press **Activate**.

Other Odoo versions are in the branches `18.0` and `19.0`.

Already using version 1.0.0? Upgrade **Stock Tolerance Rules** (`-u dnw_stock_tolerance`). This also upgrades Receipt Tolerance. Upgrading only Receipt Tolerance is not enough.

Try new modules on a copy of your database first. The [user guide](docs/user-guide.md) shows the setup and daily use. Known limits are in the README of each module.

## How it is tested

Automatic tests on Community, on Enterprise and on an empty database, and tests on the real screens. The Barcode module runs on Enterprise only.

| | Requirements | Test plan | Test report |
|---|---|---|---|
| Receipt Tolerance | [Read](docs/requirements.md) | [Read](docs/test-plan.md) | [Read](docs/test-report.md) |
| Barcode | [Read](docs/barcode-requirements.md) | [Read](docs/barcode-functional-tests.md) | [Read](docs/barcode-test-report.md) |

[How we work](docs/TEAM.md) explains the four roles behind each module.

Also free: [Realistic Promise Dates](https://github.com/daniel-w98/dw-realistic-promise-date), which shows on each quote line when the goods can ship, and why.

## Help and contact

Found a problem or missing something? Write to [hello@danielwidjojo.dev](mailto:hello@danielwidjojo.dev). Please add your Odoo version, the edition and the steps.

Need an Odoo implementation, a custom module or training? See [danielwidjojo.dev](https://danielwidjojo.dev).

## Licence

[LGPL-3](LICENSE). Odoo is a trademark of Odoo S.A. These modules are not made or endorsed by Odoo S.A.
