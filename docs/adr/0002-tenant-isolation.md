# ADR-0002: Tenant isolation derived from the authenticated user, enforced in the backend
**Status:** Accepted

## Context
Different companies have different contract prices and must never see each other's quotes, orders or prices.

## Decision
Every row that belongs to a company carries `company_id`. The tenant is **always taken from the authenticated user** (re-read from the DB per request), never from the request body, query or path. A path `company_id` that differs from the caller's yields `403 CROSS_TENANT_FORBIDDEN`; a foreign object id yields `404` (existence is not leaked). Roles (`buyer`, `approver`, `company_admin`, `platform_admin`) are checked by backend dependencies.

## Alternatives considered
1. PostgreSQL row-level security (RLS) with a per-request `SET app.tenant`. 2. Schema-per-tenant. 3. Trusting a tenant claim in the JWT.

## Pros
Simple, testable at the API layer, works with pooled connections; revoking a role takes effect immediately because claims are not cached in the token.

## Cons
A forgotten `WHERE company_id` would leak data – RLS would be a second line of defence.

## Consequences
All tenant queries go through tenant-scoped helpers; RLS is listed as a hardening follow-up, not implemented.

## Validation evidence
`tests/integration/test_scenario_c_tenant_isolation.py` (12 tests: per-tenant price, foreign contract/quote/order access, list isolation, ignored tenant hints, forged tokens, role enforcement) and the live smoke checks `C:` in `tests/smoke/live_smoke.py`.
