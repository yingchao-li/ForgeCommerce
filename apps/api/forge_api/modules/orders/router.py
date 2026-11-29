from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import selectinload

from forge_api.core.deps import DB, TenantUser
from forge_api.core.errors import NotFound
from forge_api.core.money import line_total, q
from forge_api.core.schemas import Page
from forge_api.modules.catalog.models import Product
from forge_api.modules.identity.models import Company
from forge_api.modules.inventory.models import InventoryItem
from forge_api.modules.orders import service
from forge_api.modules.orders.models import CartItem, Order
from forge_api.modules.orders.schemas import (
    CartItemIn,
    CartLineOut,
    CartOut,
    CheckoutIn,
    OrderEventOut,
    OrderLineOut,
    OrderOut,
    OrderSummary,
)
from forge_api.modules.pricing.service import load_ladders, pick_price
from forge_api.modules.quotes import service as quote_service
from forge_api.modules.quotes.schemas import QuoteOut

router = APIRouter(tags=["orders"])


def summary(o: Order, company_name: str | None = None) -> OrderSummary:
    return OrderSummary(id=o.id, number=o.number, status=o.status, erp_sync_status=o.erp_sync_status, po_reference=o.po_reference,
                        currency=o.currency, total=o.total, line_count=len(o.lines), company_id=o.company_id,
                        company_name=company_name, created_at=o.created_at)


def detail(o: Order, company_name: str | None = None) -> OrderOut:
    return OrderOut(**summary(o, company_name).model_dump(), erp_reference=o.erp_reference, quote_id=o.quote_id,
                    shipping_address=o.shipping_address, placed_by=o.placed_by,
                    lines=[OrderLineOut.model_validate(l) for l in o.lines],
                    events=[OrderEventOut.model_validate(e) for e in sorted(o.events, key=lambda e: e.created_at)])


# ------------------------------------------------------------------ cart
def _cart(db: DB, user: TenantUser) -> CartOut:
    rows = db.execute(select(CartItem, Product, InventoryItem).join(Product, Product.id == CartItem.product_id)
                      .outerjoin(InventoryItem, InventoryItem.product_id == Product.id)
                      .where(CartItem.user_id == user.id).order_by(Product.name)).all()
    ladders = load_ladders(db, user.company_id, [p.id for _, p, _ in rows])
    lines, total = [], Decimal("0")
    for ci, p, inv in rows:
        r = pick_price(ladders[p.id], ci.quantity)
        lt = line_total(r.unit_price, ci.quantity)
        total += lt
        available = max(0, inv.on_hand - inv.reserved) if inv else 0
        lines.append(CartLineOut(product_id=p.id, sku=p.sku, name=p.name, image_key=p.image_key, quantity=ci.quantity,
                                 unit_price=r.unit_price, line_total=lt, price_source=r.source, contract_name=r.contract_name,
                                 available=available, in_stock=available >= ci.quantity))
    return CartOut(lines=lines, total=q(total), currency="EUR", item_count=sum(l.quantity for l in lines))


@router.get("/cart", response_model=CartOut)
def get_cart(user: TenantUser, db: DB) -> CartOut:
    return _cart(db, user)


@router.put("/cart/items", response_model=CartOut, summary="Set the quantity of a product in the cart (upsert)")
def put_cart_item(body: CartItemIn, user: TenantUser, db: DB) -> CartOut:
    if db.get(Product, body.product_id) is None:
        raise NotFound("Product not found")
    item = db.get(CartItem, (user.id, body.product_id))
    if item:
        item.quantity = body.quantity
    else:
        db.add(CartItem(user_id=user.id, product_id=body.product_id, quantity=body.quantity))
    db.commit()
    return _cart(db, user)


@router.delete("/cart/items/{product_id}", response_model=CartOut)
def delete_cart_item(product_id: uuid.UUID, user: TenantUser, db: DB) -> CartOut:
    db.execute(delete(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product_id))
    db.commit()
    return _cart(db, user)


@router.delete("/cart", response_model=CartOut)
def clear_cart(user: TenantUser, db: DB) -> CartOut:
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return _cart(db, user)


@router.post("/cart/checkout", response_model=OrderOut, status_code=201,
             summary="Place a purchase order from the cart. Send an Idempotency-Key header to make retries safe.")
def checkout(body: CheckoutIn, user: TenantUser, db: DB, response: Response,
             idempotency_key: Annotated[str | None, Header(max_length=80)] = None) -> OrderOut:
    items = [service.LineInput(ci.product_id, ci.quantity) for ci in db.execute(select(CartItem).where(CartItem.user_id == user.id)).scalars()]
    order, created = service.place_order(db, actor=user, items=items, po_reference=body.po_reference,
                                         shipping_address=body.shipping_address.model_dump(), idempotency_key=idempotency_key)
    if created:
        db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    response.status_code = 201 if created else 200
    return detail(order)


@router.post("/cart/request-quote", response_model=QuoteOut, status_code=201, summary="Turn the cart into a draft Request for Quotation")
def request_quote(user: TenantUser, db: DB, title: str = "") -> QuoteOut:
    from forge_api.modules.quotes.router import quote_out
    items = [quote_service.QuoteLineInput(ci.product_id, ci.quantity) for ci in db.execute(select(CartItem).where(CartItem.user_id == user.id)).scalars()]
    quote = quote_service.create_quote(db, user, items, title or "Request for quotation", "")
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return quote_out(db, user, quote)


# ------------------------------------------------------------------ orders
@router.get("/orders", response_model=Page[OrderSummary])
def list_orders(user: TenantUser, db: DB, status: str | None = None, q_: Annotated[str | None, Query(alias="q", max_length=60)] = None,
                page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20) -> Page[OrderSummary]:
    stmt = select(Order).where(Order.company_id == user.company_id)  # tenant filter: always from the authenticated user
    if status:
        stmt = stmt.where(Order.status == status)
    if q_:
        like = f"%{q_.strip()}%"
        stmt = stmt.where(or_(Order.number.ilike(like), Order.po_reference.ilike(like)))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.options(selectinload(Order.lines)).order_by(Order.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).scalars().all()
    return Page[OrderSummary](items=[summary(o) for o in rows], total=total, page=page, page_size=page_size)


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: uuid.UUID, user: TenantUser, db: DB) -> OrderOut:
    order = service.get_order(db, order_id, company_id=user.company_id)
    return detail(order, db.get(Company, order.company_id).name)  # type: ignore[union-attr]


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: uuid.UUID, user: TenantUser, db: DB) -> OrderOut:
    order = service.cancel_order(db, user, order_id)
    db.commit()
    return detail(order)


@router.get("/company/overview", tags=["company"], summary="Procurement overview KPIs for the caller's company")
def company_overview(user: TenantUser, db: DB) -> dict:
    from datetime import timedelta

    from forge_api.core.types import utcnow
    from forge_api.modules.quotes.models import Quote
    since = utcnow() - timedelta(days=30)
    cid = user.company_id
    live = Order.status != "cancelled"
    spend_30 = db.execute(select(func.coalesce(func.sum(Order.total), 0)).where(Order.company_id == cid, live, Order.created_at >= since)).scalar_one()
    orders_total = db.execute(select(func.count()).select_from(Order).where(Order.company_id == cid)).scalar_one()
    open_orders = db.execute(select(func.count()).select_from(Order).where(Order.company_id == cid, Order.status.in_(["confirmed", "processing", "shipped"]))).scalar_one()
    pending_q = db.execute(select(func.count()).select_from(Quote).where(Quote.company_id == cid, Quote.status.in_(["submitted", "under_review"]))).scalar_one()
    approved_q = db.execute(select(func.count()).select_from(Quote).where(Quote.company_id == cid, Quote.status == "approved")).scalar_one()
    trend = db.execute(select(func.date_trunc("day", Order.created_at).label("d"), func.count(), func.coalesce(func.sum(Order.total), 0))
                       .where(Order.company_id == cid, live, Order.created_at >= since).group_by("d").order_by("d")).all()
    return {"spend_30d": str(q(Decimal(spend_30))), "orders_total": orders_total, "open_orders": open_orders,
            "pending_quotes": pending_q, "approved_quotes_awaiting_order": approved_q,
            "trend": [{"day": d.date().isoformat(), "orders": n, "value": str(q(Decimal(v)))} for d, n, v in trend]}
