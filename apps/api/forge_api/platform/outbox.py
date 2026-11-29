"""Transactional outbox + inbound-event dedupe tables. Used by orders (enqueue) and integration (dispatch)."""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, Session, mapped_column

from forge_api.core.db import Base
from forge_api.core.types import created_at_col, enum_check, utcnow, uuid_pk


class OutboxStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DELIVERED = "delivered"
    DEAD = "dead"            # exhausted retries / permanent failure; visible in the ERP monitor
    CANCELLED = "cancelled"  # superseded (e.g. order cancelled before delivery)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        enum_check("status", OutboxStatus, "status_valid"),
        Index("ix_outbox_due", "next_attempt_at", postgresql_where=text("status in ('pending','in_progress')")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    aggregate_type: Mapped[str] = mapped_column(String(32))
    aggregate_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    company_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    event_type: Mapped[str] = mapped_column(String(48))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Same business event can never be enqueued twice.
    dedupe_key: Mapped[str] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(16), default=OutboxStatus.PENDING.value)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, server_default=text("now()"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at_col()
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ErpSyncAttempt(Base):
    __tablename__ = "erp_sync_attempts"
    id: Mapped[uuid.UUID] = uuid_pk()
    outbox_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("outbox_events.id", ondelete="CASCADE"), index=True)
    attempt_no: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(24))  # success | replay | transient_error | permanent_error
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = created_at_col()


class InboundEvent(Base):
    """Dedupe ledger for events received from the ERP (at-least-once delivery => duplicates are normal)."""
    __tablename__ = "inbound_events"
    event_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(48))
    outcome: Mapped[str] = mapped_column(String(24), default="applied")
    received_at: Mapped[datetime] = created_at_col()


class IntegrationState(Base):
    __tablename__ = "integration_state"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


def enqueue(db: Session, *, aggregate_type: str, aggregate_id: uuid.UUID, company_id: uuid.UUID | None,
            event_type: str, payload: dict[str, Any], dedupe_key: str) -> OutboxEvent:
    """Insert in the CALLER'S transaction: the business change and its integration event commit atomically."""
    ev = OutboxEvent(aggregate_type=aggregate_type, aggregate_id=aggregate_id, company_id=company_id,
                     event_type=event_type, payload=payload, dedupe_key=dedupe_key)
    db.add(ev)
    return ev
