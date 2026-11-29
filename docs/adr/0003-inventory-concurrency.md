# ADR-0003: Atomic conditional UPDATE for stock reservation on PostgreSQL
**Status:** Accepted

## Context
Two buyers must not both reserve the last unit. Multi-line orders must not deadlock.

## Decision
Reserve with one statement per line: `UPDATE inventory_items SET reserved = reserved + :q WHERE product_id = :p AND on_hand - reserved >= :q RETURNING …`. A row-count of 0 means insufficient stock. Lines are processed in **sorted product-id order** to give a global lock order; each reservation runs in a SAVEPOINT (`begin_nested`) so a failure rolls back only its own effect; a CHECK constraint (`reserved <= on_hand`, non-negative) is the last-resort backstop. Reservations expire (TTL) and are swept with `FOR UPDATE SKIP LOCKED`.

## Alternatives considered
1. `SELECT … FOR UPDATE` then update in Python. 2. SERIALIZABLE isolation with retries. 3. Optimistic version column. 4. Redis lock.

## Pros
No read-modify-write window, one round-trip, no external lock service, deadlock-free by ordering.

## Cons
Relies on PostgreSQL semantics (READ COMMITTED row-lock re-evaluation); SQLite would not prove it.

## Consequences
Concurrency tests must run on real PostgreSQL – they do. Redis was deliberately not introduced.

## Validation evidence
`tests/integration/test_scenario_a_concurrent_inventory.py` (11 tests incl. last-unit race, heavy contention never oversells, overlapping multi-line orders without deadlock, DB constraint backstop) and the live HTTP race in `tests/smoke/live_smoke.py` (`[201, 409]`).
