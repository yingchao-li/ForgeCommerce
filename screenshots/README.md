# ForgeCommerce – screenshots

Real captures of the running stack (storefront `:3000`, admin `:3001`, API `:8000`, ERP simulator `:9000`), taken in the Claude desktop built-in browser against the seeded demo data (29 Nov 2026). All data is synthetic.

Viewport: 1440×900 (the pane downsizes the image to 800 px wide), except the two `mobile-*` shots (375×812).
Personas: **Buyer Alpha** (Lena Hoffmann), **Approver Alpha** (Markus Weber), **Buyer Beta** (Jan de Vries), **Platform Operator** (admin console).

## `storefront/` – customer portal

| # | File | What it shows |
|---|------|---------------|
| 01 | landing-personas | Landing page, passwordless demo personas loaded from the API |
| 02 | landing-scenarios-and-scope | The three flagship scenarios, "implemented / deliberately not" |
| 03 | sign-in | Sign-in with persona picker + email form |
| 04 | overview-buyer | KPIs, order value per day, recent quotes |
| 05 | catalog-alpha-prices | Catalogue with filters; contract price vs struck-through list price |
| 06 | catalog-beta-prices-wide | Same catalogue as Beta – different prices (tenant isolation) |
| 07–08 | product-detail… | Detail page, specs, **price by quantity** (contract + volume tiers) |
| 09 | compare-3-products | Side-by-side specification comparison |
| 10–12 | cart-… | Empty cart, field validation, filled cart |
| 13 | order-placed-erp-synced | Order confirmed → ERP synced → processing, with timeline |
| 14 | orders-list | Order history with status and ERP badges |
| 15–19 | rfq-… | RFQ list and each state: draft, submitted, approved, rejected (reason) |
| 20–21 | company / profile | Team, roles, price contracts; permissions of the signed-in user |
| 22–28 | approver-… / dialogs | Approval inbox (segregation of duties), start review, approve/reject, reject-reason validation, convert-to-order dialog |
| 29–30 | mobile-… | 375 px layouts |

## `scenarios/` – the three flagship scenarios

* **A – last unit, two buyers**: `A1` one unit left → `A2` Beta's order wins → `A3` Alpha now sees *Out of stock* → `A4` cart blocks the order ("Only 0 available").
* **B – ERP outage and recovery**: `B1/B2` operator injects a 503 → `B3` the order is still *Confirmed*, ERP: Retrying → `B4` outbox monitor shows 1 queued / retrying → `B5` ERP restored, hand-off delivered after 4 attempts → `B6` the order timeline lists every attempt; no order lost, none duplicated.
* **C – cross-tenant pricing**: `C1` Alpha pays €592.54 for KD-FC-0750, `C2` Beta pays €640.77 for the same SKU.

## `admin/` – operator console

Sign-in, executive overview (live KPIs), orders, quotations (read-only oversight), products, inventory (stock levels + reservations), customer accounts, pricing contracts, ERP integration monitor with fault injection, append-only audit log, settings / demo reset.

## Notes

* These are screenshots of the **app UI at 1440 px**. They were captured before the fix for a layout bug found while taking them (cart / catalog side panels overflowed on narrow viewports); that fix is in the code, so the cart at ~1100 px and the mobile catalog are not included here.
* Regenerate or extend: run the stack (`bash run.sh`), open the URLs above and sign in with a persona.
