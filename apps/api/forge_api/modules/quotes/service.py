"""B2B quotation workflow with an explicit state machine and segregation of duties."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from forge_api.core.errors import Conflict, Forbidden, InvalidTransition, NotFound, ValidationFailed
from forge_api.core.money import line_total, q
from forge_api.core.types import utcnow
from forge_api.modules.audit.models import record as audit
from forge_api.modules.catalog.models import Product
from forge_api.modules.identity.models import Role, User
from forge_api.modules.orders import service as orders
from forge_api.modules.orders.models import Order
from forge_api.modules.pricing.service import load_ladders, pick_price
from forge_api.modules.quotes.models import Quote, QuoteEvent, QuoteLine, QuoteStatus

S = QuoteStatus
# Draft -> Submitted -> Under Review -> Approved | Rejected ; Approved -> Converted
QUOTE_TRANSITIONS: dict[str, set[str]] = {
    S.DRAFT.value: {S.SUBMITTED.value},
    S.SUBMITTED.value: {S.UNDER_REVIEW.value},
    S.UNDER_REVIEW.value: {S.APPROVED.value, S.REJECTED.value},
    S.APPROVED.value: {S.CONVERTED.value},
    S.REJECTED.value: set(),
    S.CONVERTED.value: set(),
}
REVIEWER_ROLES = {Role.APPROVER.value, Role.COMPANY_ADMIN.value}
QUOTE_VALIDITY_DAYS = 30


def assert_quote_transition(current: str, target: str) -> None:
    if target not in QUOTE_TRANSITIONS.get(current, set()):
        raise InvalidTransition(f"Quote cannot move from '{current}' to '{target}'", details={"from": current, "to": target})


@dataclass
class QuoteLineInput:
    product_id: uuid.UUID
    quantity: int


def get_quote(db: Session, user: User, quote_id: uuid.UUID, *, lock: bool = False) -> Quote:
    stmt = select(Quote).where(Quote.id == quote_id, Quote.company_id == user.company_id).options(
        selectinload(Quote.lines), selectinload(Quote.events))
    if lock:
        stmt = stmt.with_for_update(of=Quote)
    quote = db.execute(stmt).scalar_one_or_none()
    if quote is None:
        raise NotFound("Quote not found")  # same answer for 'missing' and 'belongs to another tenant'
    return quote


def _price_lines(db: Session, user: User, items: list[QuoteLineInput]) -> list[QuoteLine]:
    if not items:
        raise ValidationFailed("A quote needs at least one line")
    merged: dict[uuid.UUID, int] = {}
    for it in items:
        if it.quantity < 1 or it.quantity > orders.MAX_QTY:
            raise ValidationFailed(f"Quantity must be between 1 and {orders.MAX_QTY}")
        merged[it.product_id] = merged.get(it.product_id, 0) + it.quantity
    products = {p.id for p in db.execute(select(Product).where(Product.id.in_(list(merged)), Product.is_active.is_(True))).scalars()}
    missing = set(merged) - products
    if missing:
        raise NotFound("Unknown product in quote", details={"product_ids": [str(m) for m in missing]})
    ladders = load_ladders(db, user.company_id, list(merged))
    lines = []
    for pos, (pid, qty) in enumerate(merged.items()):
        r = pick_price(ladders[pid], qty)
        lines.append(QuoteLine(product_id=pid, position=pos, quantity=qty, unit_price=r.unit_price,
                               line_total=line_total(r.unit_price, qty), price_source=r.source))
    return lines


def _retotal(quote: Quote) -> None:
    quote.total = q(sum((l.line_total for l in quote.lines), Decimal("0")))


def _log(quote: Quote, actor: User, frm: str | None, to: str, comment: str | None = None) -> None:
    quote.events.append(QuoteEvent(actor_id=actor.id, from_status=frm, to_status=to, comment=comment))


def create_quote(db: Session, user: User, items: list[QuoteLineInput], title: str, note: str) -> Quote:
    quote = Quote(number=orders.next_number(db, "QT", "quote_number_seq"), company_id=user.company_id, created_by=user.id,
                  title=title, note=note, status=S.DRAFT.value)
    quote.lines = _price_lines(db, user, items)
    _retotal(quote)
    db.add(quote)
    db.flush()  # assign the primary key before it is referenced by the audit trail
    _log(quote, user, None, S.DRAFT.value, "Quote created")
    audit(db, action="quote.created", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user,
          detail={"number": quote.number, "total": str(quote.total)})
    return quote


def update_draft(db: Session, user: User, quote_id: uuid.UUID, items: list[QuoteLineInput] | None, title: str | None, note: str | None) -> Quote:
    quote = get_quote(db, user, quote_id, lock=True)
    if quote.status != S.DRAFT.value:
        raise Conflict("Only draft quotes can be edited", code="QUOTE_NOT_EDITABLE")
    if quote.created_by != user.id:
        raise Forbidden("Only the author can edit a draft quote")
    if items is not None:
        quote.lines.clear()
        db.flush()
        quote.lines.extend(_price_lines(db, user, items))
        _retotal(quote)
    if title is not None:
        quote.title = title
    if note is not None:
        quote.note = note
    audit(db, action="quote.updated", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user,
          detail={"total": str(quote.total)})
    return quote


def submit(db: Session, user: User, quote_id: uuid.UUID) -> Quote:
    quote = get_quote(db, user, quote_id, lock=True)
    if quote.created_by != user.id:
        raise Forbidden("Only the author can submit a quote")
    assert_quote_transition(quote.status, S.SUBMITTED.value)
    if not quote.lines:
        raise ValidationFailed("A quote needs at least one line")
    _log(quote, user, quote.status, S.SUBMITTED.value, "Submitted for approval")
    quote.status, quote.submitted_at = S.SUBMITTED.value, utcnow()
    audit(db, action="quote.submitted", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user, detail={"number": quote.number})
    return quote


def _require_reviewer(user: User, quote: Quote) -> None:
    if user.role not in REVIEWER_ROLES:
        raise Forbidden("Only approvers or company administrators can review quotes", code="REVIEWER_ROLE_REQUIRED")
    if quote.created_by == user.id:
        raise Forbidden("You cannot review your own quote (segregation of duties)", code="SELF_APPROVAL_FORBIDDEN")


def start_review(db: Session, user: User, quote_id: uuid.UUID) -> Quote:
    quote = get_quote(db, user, quote_id, lock=True)
    _require_reviewer(user, quote)
    assert_quote_transition(quote.status, S.UNDER_REVIEW.value)
    _log(quote, user, quote.status, S.UNDER_REVIEW.value, "Review started")
    quote.status = S.UNDER_REVIEW.value
    audit(db, action="quote.review_started", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user, detail={"number": quote.number})
    return quote


def approve(db: Session, user: User, quote_id: uuid.UUID, comment: str | None) -> Quote:
    quote = get_quote(db, user, quote_id, lock=True)
    _require_reviewer(user, quote)
    assert_quote_transition(quote.status, S.APPROVED.value)
    _log(quote, user, quote.status, S.APPROVED.value, comment)
    quote.status, quote.decided_by, quote.decided_at = S.APPROVED.value, user.id, utcnow()
    quote.valid_until = utcnow() + timedelta(days=QUOTE_VALIDITY_DAYS)
    audit(db, action="quote.approved", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user,
          detail={"number": quote.number, "total": str(quote.total)})
    return quote


def reject(db: Session, user: User, quote_id: uuid.UUID, reason: str) -> Quote:
    if not reason or not reason.strip():
        raise ValidationFailed("A rejection reason is required")
    quote = get_quote(db, user, quote_id, lock=True)
    _require_reviewer(user, quote)
    assert_quote_transition(quote.status, S.REJECTED.value)
    _log(quote, user, quote.status, S.REJECTED.value, reason.strip())
    quote.status, quote.decided_by, quote.decided_at, quote.rejection_reason = S.REJECTED.value, user.id, utcnow(), reason.strip()
    audit(db, action="quote.rejected", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user,
          detail={"number": quote.number, "reason": reason.strip()})
    return quote


def convert(db: Session, user: User, quote_id: uuid.UUID, *, po_reference: str | None, shipping_address: dict,
            idempotency_key: str | None) -> tuple[Order, bool]:
    quote = get_quote(db, user, quote_id, lock=True)
    if user.role not in REVIEWER_ROLES and quote.created_by != user.id:
        raise Forbidden("Only the author, an approver or an administrator can convert this quote")
    if quote.status == S.CONVERTED.value and quote.order_id:  # idempotent replay
        return orders.get_order(db, quote.order_id, company_id=user.company_id), False
    assert_quote_transition(quote.status, S.CONVERTED.value)
    if quote.valid_until and utcnow() > quote.valid_until:
        raise Conflict("The quoted prices have expired; please request a new quote", code="QUOTE_EXPIRED")
    key = idempotency_key or f"quote-convert:{quote.id}"
    order, created = orders.place_order(
        db, actor=user, quote_id=quote.id, po_reference=po_reference, shipping_address=shipping_address, idempotency_key=key,
        items=[orders.LineInput(l.product_id, l.quantity, l.unit_price, "quote") for l in quote.lines])
    _log(quote, user, quote.status, S.CONVERTED.value, f"Converted to {order.number}")
    quote.status, quote.order_id = S.CONVERTED.value, order.id
    audit(db, action="quote.converted", entity_type="quote", entity_id=quote.id, company_id=user.company_id, actor=user,
          detail={"number": quote.number, "order": order.number})
    return order, created
