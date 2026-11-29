# ADR-0007: URI-versioned API with a uniform error envelope
**Status:** Accepted

## Context
Two separate frontends and an ERP integrate with the API; contracts must be explicit and stable.

## Decision
All business routes live under `/api/v1`; breaking changes would ship as `/api/v2` side by side. Errors always use `{"error": {"code", "message", "details", "request_id"}}`. Money is a `Decimal` serialised as a string. OpenAPI is exported to `packages/api-contracts/openapi.json`.

## Alternatives considered
1. Header/media-type versioning. 2. Unversioned API. 3. Problem+JSON (RFC 9457).

## Pros
Simple to route and test; frontends branch on `code`; no float rounding.

## Cons
Custom envelope instead of the RFC format.

## Consequences
Generated TS types are not yet produced (types are hand-written in each app) – a listed limitation.

## Validation evidence
`tests/contract/test_openapi_contract.py` (committed spec equals the live spec; core operations present; `/api/v1` prefix).
