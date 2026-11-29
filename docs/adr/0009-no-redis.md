# ADR-0009: Do not introduce Redis
**Status:** Accepted

## Context
The brief allows Redis only if genuinely necessary.

## Decision
No Redis. Locking uses PostgreSQL atomic updates and `SKIP LOCKED`; the queue is the transactional outbox; there is no session store (stateless JWT) and no cache whose staleness could mis-price a tenant.

## Alternatives considered
Redis for locks, queue, cache, rate limiting.

## Pros
One stateful dependency; no dual-write or lock-expiry hazards.

## Cons
No ready rate limiter or shared cache; read-heavy catalog traffic would hit PostgreSQL.

## Consequences
Revisit if catalog read load or rate limiting becomes a measured problem.

## Validation evidence
Scenarios A and B pass on PostgreSQL alone.
