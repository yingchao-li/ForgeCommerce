from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from forge_api.core.deps import DB, TenantUser
from forge_api.core.schemas import Page
from forge_api.modules.catalog.models import Product
from forge_api.modules.identity.models import Company, User
from forge_api.modules.orders.router import detail as order_detail
from forge_api.modules.orders.schemas import OrderOut
from forge_api.modules.quotes import service
from forge_api.modules.quotes.models import Quote, QuoteStatus
from forge_api.modules.quotes.schemas import (
    CommentIn,
    ConvertIn,
    QuoteCreate,
    QuoteEventOut,
    QuoteLineOut,
    QuoteOut,
    QuoteSummary,
    QuoteUpdate,
    RejectIn,
)

router = APIRouter(prefix="/quotes", tags=["quotes"])


def allowed_actions(user: User, quote: Quote) -> list[str]:
    s, mine = quote.status, quote.created_by == user.id
    reviewer = user.role in service.REVIEWER_ROLES and not mine
    acts: list[str] = []
    if s == QuoteStatus.DRAFT.value and mine:
        acts += ["edit", "submit"]
    if s == QuoteStatus.SUBMITTED.value and reviewer:
        acts += ["start_review"]
    if s == QuoteStatus.UNDER_REVIEW.value and reviewer:
        acts += ["approve", "reject"]
    if s == QuoteStatus.APPROVED.value and (mine or user.role in service.REVIEWER_ROLES):
        acts += ["convert"]
    return acts


def summary_of(db: DB, quote: Quote, company_name: str | None = None) -> QuoteSummary:
    author = db.get(User, quote.created_by)
    return QuoteSummary(id=quote.id, number=quote.number, title=quote.title, status=quote.status, total=quote.total,
                        currency=quote.currency, line_count=len(quote.lines), created_by=quote.created_by,
                        created_by_name=author.full_name if author else "?", company_id=quote.company_id, company_name=company_name,
                        submitted_at=quote.submitted_at, valid_until=quote.valid_until, order_id=quote.order_id, created_at=quote.created_at)


def quote_out(db: DB, user: User | None, quote: Quote, company_name: str | None = None) -> QuoteOut:
    names = {u.id: u.full_name for u in db.execute(select(User).where(User.id.in_({e.actor_id for e in quote.events}))).scalars()}
    prods = {p.id: p for p in db.execute(select(Product).where(Product.id.in_([l.product_id for l in quote.lines]))).scalars()}
    return QuoteOut(
        **summary_of(db, quote, company_name).model_dump(), note=quote.note, rejection_reason=quote.rejection_reason,
        lines=[QuoteLineOut(product_id=l.product_id, sku=prods[l.product_id].sku, name=prods[l.product_id].name, quantity=l.quantity,
                            unit_price=l.unit_price, line_total=l.line_total, price_source=l.price_source) for l in quote.lines],
        events=[QuoteEventOut(from_status=e.from_status, to_status=e.to_status, actor_name=names.get(e.actor_id, "?"),
                              comment=e.comment, created_at=e.created_at) for e in sorted(quote.events, key=lambda e: e.created_at)],
        allowed_actions=allowed_actions(user, quote) if user else [])


@router.get("", response_model=Page[QuoteSummary])
def list_quotes(user: TenantUser, db: DB, status: str | None = None, mine: bool = False, inbox: bool = False,
                q_: Annotated[str | None, Query(alias="q", max_length=60)] = None,
                page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20) -> Page[QuoteSummary]:
    stmt = select(Quote).where(Quote.company_id == user.company_id)
    if status:
        stmt = stmt.where(Quote.status == status)
    if mine:
        stmt = stmt.where(Quote.created_by == user.id)
    if inbox:  # approver inbox: awaiting a decision, authored by somebody else
        stmt = stmt.where(Quote.status.in_([QuoteStatus.SUBMITTED.value, QuoteStatus.UNDER_REVIEW.value]), Quote.created_by != user.id)
    if q_:
        like = f"%{q_.strip()}%"
        stmt = stmt.where(or_(Quote.number.ilike(like), Quote.title.ilike(like)))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.options(selectinload(Quote.lines)).order_by(Quote.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).scalars().all()
    return Page[QuoteSummary](items=[summary_of(db, r) for r in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=QuoteOut, status_code=201)
def create(body: QuoteCreate, user: TenantUser, db: DB) -> QuoteOut:
    quote = service.create_quote(db, user, [service.QuoteLineInput(l.product_id, l.quantity) for l in body.lines], body.title, body.note)
    db.commit()
    return quote_out(db, user, quote)


@router.get("/{quote_id}", response_model=QuoteOut)
def get(quote_id: uuid.UUID, user: TenantUser, db: DB) -> QuoteOut:
    quote = service.get_quote(db, user, quote_id)
    return quote_out(db, user, quote, db.get(Company, quote.company_id).name)  # type: ignore[union-attr]


@router.put("/{quote_id}", response_model=QuoteOut, summary="Edit a draft quote (author only)")
def update(quote_id: uuid.UUID, body: QuoteUpdate, user: TenantUser, db: DB) -> QuoteOut:
    items = [service.QuoteLineInput(l.product_id, l.quantity) for l in body.lines] if body.lines is not None else None
    quote = service.update_draft(db, user, quote_id, items, body.title, body.note)
    db.commit()
    return quote_out(db, user, quote)


def _act(fn, db, user, quote_id, *a):  # type: ignore[no-untyped-def]
    quote = fn(db, user, quote_id, *a)
    db.commit()
    return quote_out(db, user, quote)


@router.post("/{quote_id}/submit", response_model=QuoteOut)
def submit(quote_id: uuid.UUID, user: TenantUser, db: DB) -> QuoteOut:
    return _act(service.submit, db, user, quote_id)


@router.post("/{quote_id}/start-review", response_model=QuoteOut)
def start_review(quote_id: uuid.UUID, user: TenantUser, db: DB) -> QuoteOut:
    return _act(service.start_review, db, user, quote_id)


@router.post("/{quote_id}/approve", response_model=QuoteOut)
def approve(quote_id: uuid.UUID, user: TenantUser, db: DB, body: CommentIn | None = None) -> QuoteOut:
    return _act(service.approve, db, user, quote_id, body.comment if body else None)


@router.post("/{quote_id}/reject", response_model=QuoteOut)
def reject(quote_id: uuid.UUID, body: RejectIn, user: TenantUser, db: DB) -> QuoteOut:
    return _act(service.reject, db, user, quote_id, body.reason)


@router.post("/{quote_id}/convert", response_model=OrderOut, status_code=201, summary="Convert an approved quote into an order (idempotent)")
def convert(quote_id: uuid.UUID, body: ConvertIn, user: TenantUser, db: DB, response: Response,
            idempotency_key: Annotated[str | None, Header(max_length=80)] = None) -> OrderOut:
    order, created = service.convert(db, user, quote_id, po_reference=body.po_reference,
                                     shipping_address=body.shipping_address.model_dump(), idempotency_key=idempotency_key)
    db.commit()
    response.status_code = 201 if created else 200
    return order_detail(order)
