# ADR-0005: Transactional outbox + idempotent ERP hand-off with bounded retries
**Status:** Accepted

## Context
The ERP can time out, return 500, be unavailable, be slow, or commit and then lose the response. An order must never be lost or duplicated.

## Decision
The order and its `outbox_events` row commit in the same DB transaction. A dispatcher claims due rows (`FOR UPDATE SKIP LOCKED`, lease, no locks held during HTTP), calls the ERP with idempotency key `forge:<order_number>`, and on failure schedules the next attempt with bounded exponential backoff plus jitter. After `OUTBOX_MAX_ATTEMPTS` the row is dead-lettered; permanent 4xx dead-letter immediately; an operator can re-queue. Inbound ERP events are HMAC-SHA256 signed, de-duplicated by `event_id` (`inbound_events`), and never regress an order status.

## Alternatives considered
1. Call the ERP inside the request. 2. Message broker (RabbitMQ/Kafka). 3. Redis queue.

## Pros
No dual-write problem; survives crashes and outages; no extra infrastructure; visible and operable in the admin monitor.

## Cons
Polling latency; the worker is embedded in the API process in the demo.

## Consequences
Exactly-once *effect* is achieved by at-least-once delivery + idempotent receiver. Redis/broker are unnecessary at this scale.

## Validation evidence
`tests/integration/test_scenario_b_erp_failure_recovery.py` (12 tests: outage+recovery, timeout-after-commit replay, bounded retry→dead-letter→requeue, worker crash lease recovery, duplicate and out-of-order events, signature checks) and live smoke `B:` against the running simulator with `http_500` injected then cleared.
