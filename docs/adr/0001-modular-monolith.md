# ADR-0001: Modular monolith instead of microservices
**Status:** Accepted

## Context
One small team, one deployable demo, strong transactional needs (stock reservation + order + outbox row must commit atomically). The ERP is the only external boundary.

## Decision
A single FastAPI application with modules `identity, audit, inventory, catalog, pricing, orders, quotes, integration, admin` and a tiny shared kernel `platform/outbox`. Modules talk through Python service functions, not HTTP. The ERP simulator is a *separate process* because it models an external system.

## Alternatives considered
1. Microservices per bounded context. 2. One undifferentiated "app" package with no boundaries.

## Pros
One transaction spans stock, order and outbox (no sagas for the core path); trivial local run; refactorable boundaries.

## Cons
Modules share a process and database; discipline is needed to keep boundaries.

## Consequences
Boundaries are enforced by tests rather than the network. Known router-level coupling is documented in `docs/architecture/module-dependencies.md`. A module can be extracted later because it already owns its tables and service API.

## Validation evidence
`apps/api/tests/unit/test_architecture.py` (domain layer acyclic, no domain→router imports, leaf modules) – 4 passed in this repo's run.
