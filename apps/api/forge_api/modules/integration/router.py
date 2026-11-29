"""ERP-facing endpoints: inbound events (HMAC-authenticated) and operator controls."""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel
from sqlalchemy import func, select

from forge_api.core.config import get_settings
from forge_api.core.deps import DB, PlatformAdmin
from forge_api.core.errors import DomainError, NotFound, Unauthorized
from forge_api.core.schemas import Page
from forge_api.core.security import verify_signature
from forge_api.modules.integration import dispatcher, inbound
from forge_api.modules.integration.erp_client import ErpPermanentError, ErpTransientError
from forge_api.modules.integration.worker import make_client
from forge_api.modules.orders.models import Order
from forge_api.platform.outbox import ErpSyncAttempt, OutboxEvent

router = APIRouter(tags=["integration"])


class UpstreamUnavailable(DomainError):
    status_code, code = 502, "ERP_UNREACHABLE"


@router.post("/integration/erp/events", summary="Inbound ERP events (HMAC-SHA256 signed, idempotent by event_id)")
async def erp_events(request: Request, db: DB, x_forge_signature: str | None = Header(default=None)) -> dict[str, str]:
    raw = await request.body()
    if not verify_signature(get_settings().erp_callback_secret, raw, x_forge_signature):
        raise Unauthorized("Invalid event signature")
    outcome = inbound.handle_event(db, raw)
    db.commit()
    return {"status": outcome}  # 200 for duplicates too: the sender must not retry an already-applied event


def _outbox_row(ev: OutboxEvent, order: Order | None) -> dict[str, Any]:
    return {"id": str(ev.id), "order_id": str(ev.aggregate_id), "order_number": ev.payload.get("order_number"),
            "company_name": ev.payload.get("customer", {}).get("name"), "event_type": ev.event_type, "status": ev.status,
            "attempts": ev.attempts, "next_attempt_at": ev.next_attempt_at, "last_error": ev.last_error,
            "created_at": ev.created_at, "delivered_at": ev.delivered_at, "total": ev.payload.get("total"),
            "erp_reference": order.erp_reference if order else None}


@router.get("/admin/integration/outbox", response_model=Page[dict])
def outbox(db: DB, _: PlatformAdmin, status: str | None = None, page: int = 1, page_size: int = 25) -> Page[dict]:
    stmt = select(OutboxEvent, Order).join(Order, Order.id == OutboxEvent.aggregate_id)
    if status:
        stmt = stmt.where(OutboxEvent.status == status)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.order_by(OutboxEvent.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return Page[dict](items=[_outbox_row(e, o) for e, o in rows], total=total, page=page, page_size=page_size)


@router.get("/admin/integration/outbox/{outbox_id}/attempts", response_model=list[dict])
def attempts(outbox_id: uuid.UUID, db: DB, _: PlatformAdmin) -> list[dict]:
    rows = db.execute(select(ErpSyncAttempt).where(ErpSyncAttempt.outbox_id == outbox_id).order_by(ErpSyncAttempt.attempt_no)).scalars().all()
    return [{"attempt_no": a.attempt_no, "outcome": a.outcome, "http_status": a.http_status, "error": a.error,
             "duration_ms": a.duration_ms, "created_at": a.created_at} for a in rows]


@router.post("/admin/integration/outbox/{outbox_id}/retry", response_model=dict, summary="Re-queue a dead-lettered ERP hand-off")
def retry(outbox_id: uuid.UUID, db: DB, admin: PlatformAdmin) -> dict:
    ev = dispatcher.requeue_dead(db, outbox_id)
    db.commit()
    return {"id": str(ev.id), "status": ev.status}


class ProcessOut(BaseModel):
    claimed: int
    delivered: int
    retried: int
    dead: int


@router.post("/admin/integration/process", response_model=ProcessOut, summary="Run the dispatcher once, now (ignores backoff timers only for due events)")
def process_now(_: PlatformAdmin) -> ProcessOut:
    from forge_api.core.db import get_sessionmaker
    r = dispatcher.process_batch(get_sessionmaker(), make_client())
    return ProcessOut(claimed=r.claimed, delivered=r.delivered, retried=r.retried, dead=r.dead)


@router.post("/admin/integration/inventory-sync", response_model=dict)
def inventory_sync(db: DB, _: PlatformAdmin) -> dict:
    try:
        res = inbound.sync_inventory(db, make_client())
    except ErpTransientError as exc:
        raise UpstreamUnavailable(str(exc)) from exc
    db.commit()
    return res


@router.get("/admin/integration/erp/faults", response_model=dict)
def get_faults(_: PlatformAdmin) -> dict:
    try:
        return make_client().get_faults()
    except (ErpTransientError, ErpPermanentError) as exc:
        raise UpstreamUnavailable(str(exc)) from exc


@router.put("/admin/integration/erp/faults", response_model=dict, summary="Configure ERP simulator fault injection (demo only)")
def set_faults(config: dict[str, Any], db: DB, admin: PlatformAdmin) -> dict:
    from forge_api.modules.audit.models import record as audit
    try:
        res = make_client().set_faults(config)
    except (ErpTransientError, ErpPermanentError) as exc:
        raise UpstreamUnavailable(str(exc)) from exc
    audit(db, action="erp.fault_configured", entity_type="erp", entity_id="simulator", company_id=None, actor=admin, detail=config)
    db.commit()
    return res


@router.post("/admin/integration/erp/orders/{order_id}/status", response_model=dict, summary="Ask the ERP simulator to progress an order (it then calls back, possibly duplicating)")
def erp_progress(order_id: uuid.UUID, body: dict[str, str], db: DB, _: PlatformAdmin) -> dict:
    order = db.get(Order, order_id)
    if order is None or not order.erp_reference:
        raise NotFound("Order is not known to the ERP yet")
    try:
        return make_client().advance_order(order.erp_reference, body.get("status", ""))
    except (ErpTransientError, ErpPermanentError) as exc:
        raise UpstreamUnavailable(str(exc)) from exc
