# Architecture Decision Records
| # | Decision |
|---|---|
| [0001](0001-modular-monolith.md) | Modular monolith |
| [0002](0002-tenant-isolation.md) | Tenant isolation from the authenticated user |
| [0003](0003-inventory-concurrency.md) | Atomic conditional UPDATE for reservations |
| [0004](0004-idempotent-orders.md) | Idempotency keys for orders |
| [0005](0005-erp-outbox.md) | Transactional outbox + idempotent ERP hand-off |
| [0006](0006-authentication.md) | JWT subject-only, sessionStorage, demo login rules |
| [0007](0007-api-versioning-and-errors.md) | URI versioning, error envelope, Decimal strings |
| [0008](0008-frontend-separation.md) | Separate storefront and admin apps |
| [0009](0009-no-redis.md) | No Redis |
| [0010](0010-real-postgres-testing.md) | Real PostgreSQL + real ERP simulator in tests |
