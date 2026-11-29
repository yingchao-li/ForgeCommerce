from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from forge_api.core.db import Base
from forge_api.core.types import created_at_col, enum_check, utcnow, uuid_pk


class ReservationStatus(str, Enum):
    ACTIVE = "active"        # stock held, not yet consumed
    CONFIRMED = "confirmed"  # consumed by a confirmed order
    RELEASED = "released"    # explicitly released
    EXPIRED = "expired"      # hold timed out
    RETURNED = "returned"    # confirmed stock returned after order cancellation


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    __table_args__ = (
        CheckConstraint("on_hand >= 0", name="on_hand_nonneg"),
        CheckConstraint("reserved >= 0", name="reserved_nonneg"),
        # Last line of defence: even a buggy code path cannot oversell.
        CheckConstraint("reserved <= on_hand", name="reserved_le_on_hand"),
    )
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), primary_key=True)
    on_hand: Mapped[int] = mapped_column(Integer, default=0)
    reserved: Mapped[int] = mapped_column(Integer, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, default=5)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow,
                                                 server_default=text("now()"))


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_pos"),
        enum_check("status", ReservationStatus, "status_valid"),
        Index("ix_reservations_active_expiry", "expires_at", postgresql_where=text("status = 'active'")),
        UniqueConstraint("company_id", "idempotency_key", name="uq_reservations_company_idem"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), index=True)
    company_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("companies.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"))
    order_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True, index=True)  # soft ref: orders depend on inventory
    quantity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default=ReservationStatus.ACTIVE.value)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow,
                                                 server_default=text("now()"))


class InventoryAdjustment(Base):
    """Append-only stock movements that are not order driven (ERP goods receipts, manual corrections)."""
    __tablename__ = "inventory_adjustments"
    __table_args__ = (UniqueConstraint("source", "external_id", name="uq_adjustment_source_external"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), index=True)
    delta: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(32))  # 'manual' | 'erp'
    external_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = created_at_col()
