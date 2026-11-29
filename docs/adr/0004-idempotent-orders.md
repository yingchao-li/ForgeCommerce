# ADR-0004: Idempotency keys for order creation
**Status:** Accepted

## Context
Browsers retry, users double-click, networks drop responses. Orders must not be duplicated.

## Decision
`POST /cart/checkout` and `POST /quotes/{id}/convert` accept an `Idempotency-Key` header. A unique constraint on `(company_id, idempotency_key)` makes creation race-safe; the first call returns `201`, replays return `200` with the same order. The storefront keeps one UUID per attempt in a ref, reuses it on retry, and renews it after success.

## Alternatives considered
1. Client-side button disabling only. 2. Server-side dedupe by cart hash. 3. Idempotency table with stored responses.

## Pros
Correct under concurrency; no response cache to expire; scoped per tenant.

## Cons
Clients must send a key (without it, no protection); a key reused with a different body is not diffed.

## Consequences
Quote conversion is additionally guarded by the quote state machine (`approved → converted`).

## Validation evidence
`test_idempotent_checkout_under_concurrent_retries_creates_one_order`; live smoke `convert idempotent (201 then 200, same order)`.
