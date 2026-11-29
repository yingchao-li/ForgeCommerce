# Module dependency overview

Measured from the code (imports of `models`, `schemas`, `service`; routers excluded). The domain layer is acyclic and
this is **enforced** by `apps/api/tests/unit/test_architecture.py`.

| Module | Depends on (domain layer) |
|---|---|
| audit, inventory, identity | identity → audit; inventory → (leaf) |
| catalog | inventory |
| pricing | catalog |
| orders | audit, catalog, identity, inventory, pricing, platform/outbox |
| quotes | audit, catalog, identity, orders, pricing |
| integration | audit, catalog, inventory, orders, platform/outbox |
| admin | read-only façade over all of the above |

Order of layering: `audit/identity/inventory ← catalog ← pricing ← orders ← quotes`, with `integration` above `orders`.

**Known coupling (honest note).** At the *HTTP router* layer there are two intentional cross-module compositions:
`catalog.router` calls `pricing.service` (price per tenant on product reads) and `orders.router` exposes
`/cart/request-quote`, calling the quotes module. These are routers composing use-cases, not domain cycles; the
architecture test allows cycles only there. Extracting `cart → quote` into an application-service module would remove it.
