# ADR-0010: Test against a real PostgreSQL and a real ERP simulator
**Status:** Accepted

## Context
Concurrency and migration behaviour cannot be proven with SQLite or mocks.

## Decision
The pytest harness builds the schema with Alembic migrations on a real PostgreSQL, seeds the demo dataset, and serves the ERP simulator over HTTP on a free port. Nothing is mocked at the persistence or integration boundary.

## Alternatives considered
SQLite in-memory; mocked HTTP client; testcontainers.

## Pros
Tests exercise the same constraints, locking and HTTP failure modes as production.

## Cons
Needs a PostgreSQL instance (CI uses a service container; here an embedded binary was used because Docker was unavailable).

## Consequences
`TEST_DATABASE_URL` selects the database.

## Validation evidence
Full backend suite results are recorded in `docs/testing/TEST_REPORT.md`.
