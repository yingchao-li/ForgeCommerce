"""Transactional inventory reservation (ADR-0004).

Concurrency control: a single *conditional UPDATE* per product,

    UPDATE inventory_items SET reserved = reserved + :q
     WHERE product_id = :p AND on_hand - reserved >= :q
 RETURNING on_hand, reserved

The predicate and the write are one atomic statement; PostgreSQL takes the row lock for the update and, under
READ COMMITTED, re-evaluates the predicate against the latest committed row version after waiting on a
concurrent writer. Two buyers racing for the last unit therefore cannot both succeed. CHECK constraints on the table
(reserved <= on_hand) are a backstop. Multi-line orders reserve in product-id order so lock acquisition order is
globally consistent (no deadlocks between orders with overlapping lines).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from forge_api.core.errors import Conflict, InsufficientStock, NotFound
from forge_api.core.types import utcnow
from forge_api.modules.inventory.models import (
    InventoryAdjustment,
    InventoryItem,
    Reservation,
    ReservationStatus,
)


def availability(db: Session, product_id: uuid.UUID) -> tuple[int, int, int]:
    row = db.execute(select(InventoryItem.on_hand, InventoryItem.reserved).where(InventoryItem.product_id == product_id)).first()
    if row is None:
        raise NotFound("Product has no inventory record")
    return row.on_hand, row.reserved, row.on_hand - row.reserved


def reserve(db: Session, *, product_id: uuid.UUID, quantity: int, company_id: uuid.UUID, user_id: uuid.UUID,
            order_id: uuid.UUID | None = None, ttl_minutes: int | None = 15, idempotency_key: str | None = None,
            sku: str | None = None) -> Reservation:
    if quantity < 1:
        raise Conflict("Quantity must be positive", code="INVALID_QUANTITY")
    if idempotency_key:
        existing = db.execute(select(Reservation).where(Reservation.company_id == company_id,
                                                        Reservation.idempotency_key == idempotency_key)).scalar_one_or_none()
        if existing:
            return existing

    got = db.execute(
        update(InventoryItem)
        .where(InventoryItem.product_id == product_id, InventoryItem.on_hand - InventoryItem.reserved >= quantity)
        .values(reserved=InventoryItem.reserved + quantity)
        .returning(InventoryItem.on_hand, InventoryItem.reserved)
    ).first()
    if got is None:
        try:
            on_hand, reserved, available = availability(db, product_id)
        except NotFound:
            raise
        raise InsufficientStock(
            f"Insufficient stock{f' for {sku}' if sku else ''}: requested {quantity}, available {available}",
            details={"product_id": str(product_id), "sku": sku, "requested": quantity, "available": available},
        )
    res = Reservation(
        product_id=product_id, company_id=company_id, user_id=user_id, quantity=quantity, order_id=order_id,
        status=ReservationStatus.ACTIVE.value, idempotency_key=idempotency_key,
        expires_at=(utcnow() + timedelta(minutes=ttl_minutes)) if ttl_minutes else None,
    )
    db.add(res)
    try:
        db.flush()
    except IntegrityError:  # concurrent duplicate idempotency key: surface the winner
        db.rollback()
        raise
    return res


def _lock_reservation(db: Session, reservation_id: uuid.UUID) -> Reservation:
    res = db.execute(select(Reservation).where(Reservation.id == reservation_id).with_for_update()).scalar_one_or_none()
    if res is None:
        raise NotFound("Reservation not found")
    return res


def confirm(db: Session, reservation_id: uuid.UUID) -> Reservation:
    """ACTIVE -> CONFIRMED: consumes the held units (on_hand and reserved both drop). Idempotent."""
    res = _lock_reservation(db, reservation_id)
    if res.status == ReservationStatus.CONFIRMED.value:
        return res
    if res.status != ReservationStatus.ACTIVE.value:
        raise Conflict(f"Reservation is {res.status} and cannot be confirmed", code="RESERVATION_NOT_ACTIVE")
    db.execute(update(InventoryItem).where(InventoryItem.product_id == res.product_id)
               .values(on_hand=InventoryItem.on_hand - res.quantity, reserved=InventoryItem.reserved - res.quantity))
    res.status = ReservationStatus.CONFIRMED.value
    res.expires_at = None
    return res


def release(db: Session, reservation_id: uuid.UUID, *, status: ReservationStatus = ReservationStatus.RELEASED) -> Reservation:
    """ACTIVE -> RELEASED/EXPIRED: returns held units to availability. Idempotent for already-released holds."""
    res = _lock_reservation(db, reservation_id)
    if res.status in (ReservationStatus.RELEASED.value, ReservationStatus.EXPIRED.value):
        return res
    if res.status != ReservationStatus.ACTIVE.value:
        raise Conflict(f"Reservation is {res.status} and cannot be released", code="RESERVATION_NOT_ACTIVE")
    db.execute(update(InventoryItem).where(InventoryItem.product_id == res.product_id)
               .values(reserved=InventoryItem.reserved - res.quantity))
    res.status = status.value
    return res


def return_stock(db: Session, reservation_id: uuid.UUID) -> Reservation:
    """CONFIRMED -> RETURNED (order cancelled before ERP transmission): units go back on hand."""
    res = _lock_reservation(db, reservation_id)
    if res.status == ReservationStatus.RETURNED.value:
        return res
    if res.status != ReservationStatus.CONFIRMED.value:
        raise Conflict(f"Reservation is {res.status}; only confirmed reservations can be returned", code="RESERVATION_NOT_CONFIRMED")
    db.execute(update(InventoryItem).where(InventoryItem.product_id == res.product_id)
               .values(on_hand=InventoryItem.on_hand + res.quantity))
    res.status = ReservationStatus.RETURNED.value
    return res


def expire_stale(db: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    ids = db.execute(
        select(Reservation.id).where(Reservation.status == ReservationStatus.ACTIVE.value, Reservation.expires_at <= now)
        .with_for_update(skip_locked=True)
    ).scalars().all()
    for rid in ids:
        release(db, rid, status=ReservationStatus.EXPIRED)
    return len(ids)


def adjust(db: Session, *, product_id: uuid.UUID, delta: int, reason: str, source: str,
           external_id: str | None = None, actor_id: uuid.UUID | None = None) -> bool:
    """Apply a stock movement. Returns False when (source, external_id) was already applied (idempotent)."""
    if external_id is not None:
        seen = db.execute(select(InventoryAdjustment.id).where(InventoryAdjustment.source == source,
                                                               InventoryAdjustment.external_id == external_id)).first()
        if seen:
            return False
    got = db.execute(
        update(InventoryItem)
        .where(InventoryItem.product_id == product_id, InventoryItem.on_hand + delta >= InventoryItem.reserved)
        .values(on_hand=InventoryItem.on_hand + delta)
        .returning(InventoryItem.on_hand)
    ).first()
    if got is None:
        raise Conflict("Adjustment would drop on-hand stock below reserved quantity", code="ADJUSTMENT_BELOW_RESERVED")
    db.add(InventoryAdjustment(product_id=product_id, delta=delta, reason=reason, source=source,
                               external_id=external_id, created_by=actor_id))
    db.flush()
    return True
