"""Order lifecycle. Placement is a single database transaction:

    claim idempotency key (insert order) -> reserve+confirm stock per line -> lines -> outbox event -> audit

If any line is short of stock the whole unit of work (including already-reserved lines) rolls back via a savepoint.
The ERP hand-off is *not* performed here; a transactional outbox row guarantees it happens eventually (ADR-0005).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from forge_api.core.errors import Conflict, InvalidTransition, NotFound, ValidationFailed
from forge_api.core.money import line_total, q
from forge_api.core.types import utcnow
from forge_api.modules.audit.models import record as audit
from forge_api.modules.catalog.models import Product
from forge_api.modules.identity.models import Company, User
from forge_api.modules.inventory import service as inventory
from forge_api.modules.inventory.models import Reservation, ReservationStatus
from forge_api.modules.orders.models import ErpSyncStatus, Order, OrderEvent, OrderLine, OrderStatus
from forge_api.modules.pricing.service import load_ladders, pick_price
from forge_api.platform.outbox import OutboxEvent, OutboxStatus, enqueue

MAX_LINES = 100
MAX_QTY = 100_000

# Explicit order state machine. ERP-driven progress is forward-only (see apply_erp_status).
ORDER_TRANSITIONS: dict[str, set[str]] = {
    OrderStatus.CONFIRMED.value: {OrderStatus.PROCESSING.value, OrderStatus.SHIPPED.value, OrderStatus.DELIVERED.value, OrderStatus.CANCELLED.value},
    OrderStatus.PROCESSING.value: {OrderStatus.SHIPPED.value, OrderStatus.DELIVERED.value},
    OrderStatus.SHIPPED.value: {OrderStatus.DELIVERED.value},
    OrderStatus.DELIVERED.value: set(),
    OrderStatus.CANCELLED.value: set(),
}


def assert_order_transition(current: str, target: str) -> None:
    if target not in ORDER_TRANSITIONS.get(current, set()):
        raise InvalidTransition(f"Order cannot move from '{current}' to '{target}'",
                                details={"from": current, "to": target})


@dataclass
class LineInput:
    product_id: uuid.UUID
    quantity: int
    unit_price: Decimal | None = None   # set when the price is fixed upstream (an approved quote)
    price_source: str | None = None


def _merge(items: list[LineInput]) -> list[LineInput]:
    merged: dict[uuid.UUID, LineInput] = {}
    for it in items:
        if it.quantity < 1 or it.quantity > MAX_QTY:
            raise ValidationFailed(f"Quantity must be between 1 and {MAX_QTY}")
        if it.product_id in merged:
            merged[it.product_id].quantity += it.quantity
        else:
            merged[it.product_id] = LineInput(it.product_id, it.quantity, it.unit_price, it.price_source)
    if not merged:
        raise ValidationFailed("An order needs at least one line")
    if len(merged) > MAX_LINES:
        raise ValidationFailed(f"An order may contain at most {MAX_LINES} lines")
    return sorted(merged.values(), key=lambda i: str(i.product_id))  # deterministic lock order


def next_number(db: Session, prefix: str, seq: str) -> str:
    n = db.execute(select(func.nextval(seq))).scalar_one()
    return f"{prefix}-{utcnow().year}-{n:06d}"


def _event(order: Order, event_type: str, detail: str | None = None) -> None:
    order.events.append(OrderEvent(event_type=event_type, detail=detail))


def place_order(db: Session, *, actor: User, items: list[LineInput], po_reference: str | None,
                shipping_address: dict, idempotency_key: str | None, quote_id: uuid.UUID | None = None) -> tuple[Order, bool]:
    """Returns (order, created). created=False means an idempotent replay of an earlier request."""
    company_id = actor.company_id
    if idempotency_key:
        existing = db.execute(select(Order).where(Order.company_id == company_id, Order.idempotency_key == idempotency_key)
                              .options(selectinload(Order.lines), selectinload(Order.events))).scalar_one_or_none()
        if existing:
            return existing, False

    items = _merge(items)
    products = {p.id: p for p in db.execute(select(Product).where(Product.id.in_([i.product_id for i in items]))).scalars()}
    for it in items:
        p = products.get(it.product_id)
        if p is None or not p.is_active:
            raise NotFound("A product in this order does not exist or is no longer available",
                           details={"product_id": str(it.product_id)})

    ladders = load_ladders(db, company_id, [i.product_id for i in items])
    priced: list[tuple[LineInput, Decimal, str]] = []
    for it in items:
        if it.unit_price is not None:
            priced.append((it, q(it.unit_price), it.price_source or "quote"))
        else:
            r = pick_price(ladders[it.product_id], it.quantity)
            priced.append((it, r.unit_price, r.source))
    total = q(sum((line_total(price, it.quantity) for it, price, _ in priced), Decimal("0")))
    company = db.get(Company, company_id)
    assert company is not None

    try:
        with db.begin_nested():  # savepoint: everything below commits or vanishes together
            order = Order(number=next_number(db, "SO", "order_number_seq"), company_id=company_id, placed_by=actor.id,
                          quote_id=quote_id, po_reference=po_reference, currency=company.currency, total=total,
                          shipping_address=shipping_address, idempotency_key=idempotency_key,
                          status=OrderStatus.CONFIRMED.value, erp_sync_status=ErpSyncStatus.PENDING.value)
            db.add(order)
            db.flush()  # claims the idempotency key: a concurrent duplicate blocks here, then fails with IntegrityError

            for pos, (it, price, source) in enumerate(priced):
                p = products[it.product_id]
                res = inventory.reserve(db, product_id=p.id, quantity=it.quantity, company_id=company_id, user_id=actor.id,
                                        order_id=order.id, ttl_minutes=None, sku=p.sku)
                inventory.confirm(db, res.id)
                order.lines.append(OrderLine(product_id=p.id, position=pos, sku=p.sku, name=p.name, quantity=it.quantity,
                                             unit_price=price, line_total=line_total(price, it.quantity), price_source=source))
            _event(order, "order.confirmed", f"{len(priced)} line(s), stock reserved and consumed")
            enqueue(db, aggregate_type="order", aggregate_id=order.id, company_id=company_id, event_type="order.created",
                    dedupe_key=f"order:{order.id}:created", payload=_erp_payload(order, company))
            audit(db, action="order.placed", entity_type="order", entity_id=order.id, company_id=company_id, actor=actor,
                  detail={"number": order.number, "total": str(total), "lines": len(priced), "quote_id": str(quote_id) if quote_id else None})
            db.flush()
    except IntegrityError as exc:
        if idempotency_key and "uq_orders_company_idem" in str(exc.orig):
            existing = db.execute(select(Order).where(Order.company_id == company_id, Order.idempotency_key == idempotency_key)
                                  .options(selectinload(Order.lines), selectinload(Order.events))).scalar_one()
            return existing, False
        raise
    return order, True


def _erp_payload(order: Order, company: Company) -> dict:
    return {
        "order_number": order.number,
        "customer": {"id": str(company.id), "name": company.name, "slug": company.slug},
        "po_reference": order.po_reference,
        "currency": order.currency,
        "total": str(order.total),
        "placed_at": utcnow().isoformat(),
        "shipping_address": order.shipping_address,
        "lines": [{"sku": l.sku, "name": l.name, "quantity": l.quantity, "unit_price": str(l.unit_price),
                   "line_total": str(l.line_total)} for l in order.lines],
    }


def get_order(db: Session, order_id: uuid.UUID, *, company_id: uuid.UUID | None, lock: bool = False) -> Order:
    """company_id=None is reserved for platform-operator code paths. Tenant endpoints ALWAYS pass the caller's tenant."""
    stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.lines), selectinload(Order.events))
    if company_id is not None:
        stmt = stmt.where(Order.company_id == company_id)
    if lock:
        stmt = stmt.with_for_update(of=Order)
    order = db.execute(stmt).scalar_one_or_none()
    if order is None:
        raise NotFound("Order not found")
    return order


def cancel_order(db: Session, actor: User, order_id: uuid.UUID) -> Order:
    order = get_order(db, order_id, company_id=actor.company_id, lock=True)
    assert_order_transition(order.status, OrderStatus.CANCELLED.value)
    # Race-safe: only cancel if the ERP hand-off has not started. A single conditional UPDATE decides the winner
    # against the dispatcher's claim (status pending -> in_progress).
    result = db.execute(update(OutboxEvent).where(OutboxEvent.aggregate_id == order.id, OutboxEvent.aggregate_type == "order",
                                                      OutboxEvent.status == OutboxStatus.PENDING.value)
                           .values(status=OutboxStatus.CANCELLED.value))
    if cast(CursorResult[Any], result).rowcount == 0:
        raise Conflict("The order has already been transmitted to the ERP and can no longer be cancelled here",
                       code="ORDER_ALREADY_IN_ERP")
    for rid in db.execute(select(Reservation.id).where(Reservation.order_id == order.id,
                                                       Reservation.status == ReservationStatus.CONFIRMED.value)
                          .order_by(Reservation.product_id)).scalars():
        inventory.return_stock(db, rid)
    order.status = OrderStatus.CANCELLED.value
    order.erp_sync_status = ErpSyncStatus.CANCELLED.value
    _event(order, "order.cancelled", f"by {actor.email}")
    audit(db, action="order.cancelled", entity_type="order", entity_id=order.id, company_id=order.company_id, actor=actor,
          detail={"number": order.number})
    return order


_RANK = {OrderStatus.CONFIRMED.value: 0, OrderStatus.PROCESSING.value: 1, OrderStatus.SHIPPED.value: 2, OrderStatus.DELIVERED.value: 3}


def apply_erp_status(db: Session, order_number: str, target: str, erp_reference: str | None = None) -> str:
    """Apply an ERP-driven status. Forward-only so late/duplicate/out-of-order events can never regress an order.
    Returns 'applied' | 'ignored'."""
    order = db.execute(select(Order).where(Order.number == order_number).with_for_update()).scalar_one_or_none()
    if order is None:
        raise NotFound("Unknown order number")
    if erp_reference and not order.erp_reference:
        order.erp_reference = erp_reference
    if order.status == OrderStatus.CANCELLED.value or target not in _RANK or _RANK[target] <= _RANK[order.status]:
        return "ignored"
    assert_order_transition(order.status, target)
    prev = order.status
    order.status = target
    _event(order, f"order.{target}", f"ERP update (was {prev})")
    audit(db, action=f"order.{target}", entity_type="order", entity_id=order.id, company_id=order.company_id,
          detail={"source": "erp", "number": order.number})
    return "applied"
