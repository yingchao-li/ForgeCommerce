"""Outbox dispatcher (ADR-0005).

  claim  : SELECT .. FOR UPDATE SKIP LOCKED, mark in_progress with a lease, COMMIT   (no locks held during HTTP)
  call   : POST to ERP with a stable Idempotency-Key (forge:<order number>)
  settle : success -> delivered/synced ; transient -> pending with bounded exponential backoff ;
           permanent or attempts exhausted -> dead (visible + manually retryable in the ERP monitor)

Crash safety: a worker that dies mid-call leaves the row in_progress; once its lease expires it is claimed again.
Because the ERP de-duplicates on the idempotency key, "uncertain completion" (timeout after the ERP committed) is
resolved by simply retrying: the replay returns the original ERP order instead of creating a second one.
"""
from __future__ import annotations

import logging
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, sessionmaker

from forge_api.core.config import Settings, get_settings
from forge_api.core.types import utcnow
from forge_api.modules.audit.models import record as audit
from forge_api.modules.integration.erp_client import ErpClient, ErpPermanentError, ErpTransientError
from forge_api.modules.orders.models import ErpSyncStatus, Order, OrderEvent
from forge_api.platform.outbox import ErpSyncAttempt, OutboxEvent, OutboxStatus

log = logging.getLogger("forge.dispatcher")


def backoff_seconds(attempt: int, *, base: float, cap: float, jitter: float = 0.2, rng: random.Random | None = None) -> float:
    """Bounded exponential backoff: base * 2^(attempt-1), capped, with +/- jitter to avoid thundering herds."""
    raw = min(cap, base * (2 ** max(0, attempt - 1)))
    if jitter <= 0:
        return raw
    r = rng or random
    return min(cap, raw * (1 + r.uniform(-jitter, jitter)))


@dataclass
class BatchResult:
    claimed: int = 0
    delivered: int = 0
    retried: int = 0
    dead: int = 0
    details: list[dict] = field(default_factory=list)


def idempotency_key_for(order_number: str) -> str:
    return f"forge:{order_number}"


def process_batch(session_factory: sessionmaker[Session], client: ErpClient, *, now: datetime | None = None,
                  settings: Settings | None = None, jitter: float = 0.2, only_outbox_id: uuid.UUID | None = None) -> BatchResult:
    s = settings or get_settings()
    now = now or utcnow()
    result = BatchResult()
    lease = timedelta(seconds=s.erp_timeout_seconds + 30)

    with session_factory() as db, db.begin():
        stmt = select(OutboxEvent).where(or_(
            and_(OutboxEvent.status == OutboxStatus.PENDING.value, OutboxEvent.next_attempt_at <= now),
            and_(OutboxEvent.status == OutboxStatus.IN_PROGRESS.value, OutboxEvent.locked_until < now),
        ))
        if only_outbox_id:
            stmt = stmt.where(OutboxEvent.id == only_outbox_id)
        rows = db.execute(stmt.order_by(OutboxEvent.next_attempt_at).limit(s.outbox_batch_size).with_for_update(skip_locked=True)).scalars().all()
        claimed = []
        for ev in rows:
            ev.status, ev.locked_until, ev.attempts = OutboxStatus.IN_PROGRESS.value, now + lease, ev.attempts + 1
            claimed.append((ev.id, ev.aggregate_id, ev.payload, ev.attempts))
    result.claimed = len(claimed)

    for outbox_id, order_id, payload, attempt_no in claimed:
        key = idempotency_key_for(payload["order_number"])
        outcome, http_status, error, ms, erp_ref = "success", None, None, 0, None
        try:
            res = client.post_purchase_order(payload, key)
            ms, http_status, erp_ref = res.duration_ms, res.status_code, res.body.get("erp_order_id")
            outcome = "replay" if res.replay else "success"
        except ErpTransientError as exc:
            outcome, error, http_status = "transient_error", str(exc), exc.http_status
        except ErpPermanentError as exc:
            outcome, error, http_status = "permanent_error", str(exc), exc.http_status

        with session_factory() as db, db.begin():
            ev = db.execute(select(OutboxEvent).where(OutboxEvent.id == outbox_id).with_for_update()).scalar_one()
            order = db.execute(select(Order).where(Order.id == order_id).with_for_update()).scalar_one()
            db.add(ErpSyncAttempt(outbox_id=outbox_id, attempt_no=attempt_no, outcome=outcome, http_status=http_status,
                                  error=error, duration_ms=ms))
            if outcome in ("success", "replay"):
                ev.status, ev.delivered_at, ev.locked_until, ev.last_error = OutboxStatus.DELIVERED.value, utcnow(), None, None
                order.erp_sync_status, order.erp_reference = ErpSyncStatus.SYNCED.value, erp_ref or order.erp_reference
                order.events.append(OrderEvent(event_type="erp.synced", detail=f"ERP order {erp_ref} (attempt {attempt_no}{', replay' if outcome == 'replay' else ''})"))
                audit(db, action="erp.synced", entity_type="order", entity_id=order.id, company_id=order.company_id,
                      detail={"attempt": attempt_no, "replay": outcome == "replay", "erp_reference": erp_ref})
                result.delivered += 1
            elif outcome == "permanent_error" or attempt_no >= s.outbox_max_attempts:
                ev.status, ev.locked_until, ev.last_error = OutboxStatus.DEAD.value, None, error
                order.erp_sync_status = ErpSyncStatus.FAILED.value
                order.events.append(OrderEvent(event_type="erp.failed", detail=f"Gave up after {attempt_no} attempt(s): {error}"[:400]))
                audit(db, action="erp.dead_lettered", entity_type="order", entity_id=order.id, company_id=order.company_id,
                      detail={"attempts": attempt_no, "error": error})
                result.dead += 1
            else:
                delay = backoff_seconds(attempt_no, base=s.outbox_backoff_base_seconds, cap=s.outbox_backoff_cap_seconds, jitter=jitter)
                ev.status, ev.locked_until, ev.last_error = OutboxStatus.PENDING.value, None, error
                ev.next_attempt_at = now + timedelta(seconds=delay)
                order.erp_sync_status = ErpSyncStatus.RETRYING.value
                order.events.append(OrderEvent(event_type="erp.retry_scheduled", detail=f"Attempt {attempt_no} failed ({error}); retry in {delay:.0f}s"[:400]))
                result.retried += 1
            result.details.append({"outbox_id": str(outbox_id), "attempt": attempt_no, "outcome": outcome})
        log.info("erp dispatch", extra={"ctx": {"outbox_id": str(outbox_id), "attempt": attempt_no, "outcome": outcome, "http": http_status}})
    return result


def requeue_dead(db: Session, outbox_id: uuid.UUID) -> OutboxEvent:
    """Operator action: put a dead-lettered event back in the queue with a fresh attempt budget."""
    ev = db.execute(select(OutboxEvent).where(OutboxEvent.id == outbox_id).with_for_update()).scalar_one_or_none()
    if ev is None:
        from forge_api.core.errors import NotFound
        raise NotFound("Outbox event not found")
    if ev.status != OutboxStatus.DEAD.value:
        from forge_api.core.errors import Conflict
        raise Conflict("Only dead-lettered events can be re-queued", code="OUTBOX_NOT_DEAD")
    ev.status, ev.attempts, ev.next_attempt_at, ev.last_error = OutboxStatus.PENDING.value, 0, utcnow(), None
    order = db.get(Order, ev.aggregate_id)
    if order:
        order.erp_sync_status = ErpSyncStatus.PENDING.value
        order.events.append(OrderEvent(event_type="erp.requeued", detail="Operator re-queued the ERP hand-off"))
    audit(db, action="erp.requeued", entity_type="order", entity_id=ev.aggregate_id, company_id=ev.company_id)
    return ev
