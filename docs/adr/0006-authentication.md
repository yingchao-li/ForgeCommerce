# ADR-0006: Short-lived JWT carrying only the subject; session token in sessionStorage
**Status:** Accepted

## Context
Roles can change, users can be deactivated, and demo mode needs password-less personas without production credentials.

## Decision
HS256 JWT with `sub` only (secret ≥ 32 chars required at start-up). Role, tenant and `is_active` are re-read from the DB on every request. Passwords use bcrypt; password login is enabled only if `SEED_USER_PASSWORD` is set. `POST /auth/demo-login` works **only** for `is_demo` users and **only** when `DEMO_MODE=true`; the operator persona sees synthetic data only. Frontends store the token in `sessionStorage` (never localStorage) and drop it on 401; business data is never cached client-side.

## Alternatives considered
1. Role/tenant claims in the token. 2. httpOnly cookie sessions + CSRF. 3. External IdP (OIDC).

## Pros
Instant revocation; no secrets in the repo; trivial demo.

## Cons
sessionStorage is readable by XSS (mitigated by strict headers and no HTML injection); an extra DB read per request.

## Consequences
Production would add an OIDC provider and cookie sessions; documented as a limitation.

## Validation evidence
`tests/unit/test_security_primitives.py`, `test_forged_and_tampered_tokens_are_rejected`, `test_roles_are_enforced_by_the_backend`; frontend `api-client.test.ts` asserts `localStorage` stays empty.
