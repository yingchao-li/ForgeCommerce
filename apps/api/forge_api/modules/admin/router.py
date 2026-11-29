"""Enterprise Admin Console API: platform operator only; the only code paths allowed to read across tenants."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from forge_api.core.config import get_settings
from forge_api.core.deps import DB, PlatformAdmin
from forge_api.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from forge_api.core.schemas import Page
from forge_api.modules.admin import service as admin_service
from forge_api.modules.audit.models import AuditLog
from forge_api.modules.audit.models import record as audit
from forge_api.modules.catalog.models import Category, Product
from forge_api.modules.catalog.schemas import ProductCreate, ProductPatch
from forge_api.modules.identity.models import Company, User
from forge_api.modules.inventory import service as inventory
from forge_api.modules.inventory.models import InventoryItem, Reservation
from forge_api.modules.inventory.schemas import AdjustIn, StockRow
from forge_api.modules.orders import service as order_service
from forge_api.modules.orders.models import Order
from forge_api.modules.orders.router import detail as order_detail
from forge_api.modules.orders.router import summary as order_summary
from forge_api.modules.orders.schemas import OrderOut, OrderSummary
from forge_api.modules.pricing.models import ContractStatus, PriceContract, PriceTier
from forge_api.modules.pricing.router import contract_detail
from forge_api.modules.pricing.schemas import ContractDetailOut, ContractIn, ContractOut
from forge_api.modules.quotes.models import Quote
from forge_api.modules.quotes.router import quote_out, summary_of
from forge_api.modules.quotes.schemas import QuoteOut, QuoteSummary

router = APIRouter(prefix="/admin", tags=["admin"])
PageQ = Annotated[int, Query(ge=1)]
SizeQ = Annotated[int, Query(ge=1, le=100)]


@router.get("/kpis", summary="Executive overview: live aggregates over orders, quotes, inventory, contracts, ERP queue")
def kpis(db: DB, _: PlatformAdmin) -> dict:
    return admin_service.kpis(db)


# ---------------------------------------------------------------- orders
@router.get("/orders", response_model=Page[OrderSummary])
def orders(db: DB, _: PlatformAdmin, status: str | None = None, erp_status: str | None = None, company_id: uuid.UUID | None = None,
           q: Annotated[str | None, Query(max_length=60)] = None, page: PageQ = 1, page_size: SizeQ = 20) -> Page[OrderSummary]:
    stmt = select(Order, Company.name).join(Company, Company.id == Order.company_id)
    if status:
        stmt = stmt.where(Order.status == status)
    if erp_status:
        stmt = stmt.where(Order.erp_sync_status == erp_status)
    if company_id:
        stmt = stmt.where(Order.company_id == company_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Order.number.ilike(like), Order.po_reference.ilike(like), Company.name.ilike(like)))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.options(selectinload(Order.lines)).order_by(Order.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return Page[OrderSummary](items=[order_summary(o, n) for o, n in rows], total=total, page=page, page_size=page_size)


@router.get("/orders/{order_id}", response_model=OrderOut)
def order(order_id: uuid.UUID, db: DB, _: PlatformAdmin) -> OrderOut:
    o = order_service.get_order(db, order_id, company_id=None)
    return order_detail(o, db.get(Company, o.company_id).name)  # type: ignore[union-attr]


# ---------------------------------------------------------------- products & inventory
@router.get("/products", response_model=Page[dict])
def products(db: DB, _: PlatformAdmin, q: Annotated[str | None, Query(max_length=60)] = None, page: PageQ = 1, page_size: SizeQ = 25) -> Page[dict]:
    stmt = select(Product, Category.name).join(Category, Category.id == Product.category_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.order_by(Product.sku).limit(page_size).offset((page - 1) * page_size)).all()
    return Page[dict](items=[{"id": str(p.id), "sku": p.sku, "name": p.name, "brand": p.brand, "category": c, "base_price": str(p.base_price),
                              "currency": p.currency, "lead_time_days": p.lead_time_days, "is_active": p.is_active} for p, c in rows],
                      total=total, page=page, page_size=page_size)


@router.post("/products", response_model=dict, status_code=201)
def create_product(body: ProductCreate, db: DB, admin: PlatformAdmin) -> dict:
    if db.get(Category, body.category_id) is None:
        raise ValidationFailed("Unknown category")
    p = Product(**body.model_dump(exclude={"initial_stock"}))
    db.add(p)
    try:
        db.flush()
    except IntegrityError as exc:
        raise Conflict(f"SKU '{body.sku}' already exists", code="SKU_EXISTS") from exc
    db.add(InventoryItem(product_id=p.id, on_hand=body.initial_stock, reserved=0))
    audit(db, action="product.created", entity_type="product", entity_id=p.id, company_id=None, actor=admin, detail={"sku": p.sku})
    db.commit()
    return {"id": str(p.id), "sku": p.sku}


@router.patch("/products/{product_id}", response_model=dict)
def patch_product(product_id: uuid.UUID, body: ProductPatch, db: DB, admin: PlatformAdmin) -> dict:
    p = db.get(Product, product_id)
    if p is None:
        raise NotFound("Product not found")
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(p, k, v)
    audit(db, action="product.updated", entity_type="product", entity_id=p.id, company_id=None, actor=admin, detail={k: str(v) for k, v in changes.items()})
    db.commit()
    return {"id": str(p.id), "sku": p.sku}


@router.get("/inventory", response_model=Page[StockRow])
def stock(db: DB, _: PlatformAdmin, low_stock: bool = False, q: Annotated[str | None, Query(max_length=60)] = None, page: PageQ = 1, page_size: SizeQ = 25) -> Page[StockRow]:
    stmt = select(InventoryItem, Product, Category.name).join(Product, Product.id == InventoryItem.product_id).join(Category, Category.id == Product.category_id)
    if low_stock:
        stmt = stmt.where(InventoryItem.on_hand - InventoryItem.reserved <= InventoryItem.reorder_level)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.sku.ilike(like)))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.order_by((InventoryItem.on_hand - InventoryItem.reserved), Product.sku).limit(page_size).offset((page - 1) * page_size)).all()
    return Page[StockRow](items=[StockRow(product_id=p.id, sku=p.sku, name=p.name, category=c, on_hand=i.on_hand, reserved=i.reserved,
                                          available=i.on_hand - i.reserved, reorder_level=i.reorder_level,
                                          low_stock=(i.on_hand - i.reserved) <= i.reorder_level) for i, p, c in rows],
                          total=total, page=page, page_size=page_size)


@router.post("/inventory/{product_id}/adjust", response_model=StockRow)
def adjust_stock(product_id: uuid.UUID, body: AdjustIn, db: DB, admin: PlatformAdmin) -> StockRow:
    inventory.adjust(db, product_id=product_id, delta=body.delta, reason=body.reason, source="manual", actor_id=admin.id)
    audit(db, action="inventory.adjusted", entity_type="product", entity_id=product_id, company_id=None, actor=admin, detail=body.model_dump())
    db.commit()
    i, p, c = db.execute(select(InventoryItem, Product, Category.name).join(Product, Product.id == InventoryItem.product_id)
                         .join(Category, Category.id == Product.category_id).where(InventoryItem.product_id == product_id)).one()
    return StockRow(product_id=p.id, sku=p.sku, name=p.name, category=c, on_hand=i.on_hand, reserved=i.reserved,
                    available=i.on_hand - i.reserved, reorder_level=i.reorder_level, low_stock=(i.on_hand - i.reserved) <= i.reorder_level)


@router.get("/inventory/reservations", response_model=list[dict])
def reservations(db: DB, _: PlatformAdmin, status: str | None = None, limit: int = 50) -> list[dict]:
    stmt = select(Reservation, Product.sku, Company.name).join(Product, Product.id == Reservation.product_id).join(Company, Company.id == Reservation.company_id)
    if status:
        stmt = stmt.where(Reservation.status == status)
    return [{"id": str(r.id), "sku": sku, "company": cn, "quantity": r.quantity, "status": r.status, "expires_at": r.expires_at,
             "order_id": str(r.order_id) if r.order_id else None, "created_at": r.created_at}
            for r, sku, cn in db.execute(stmt.order_by(Reservation.created_at.desc()).limit(min(limit, 200))).all()]


# ---------------------------------------------------------------- customers & contracts
@router.get("/companies", response_model=list[dict])
def companies(db: DB, _: PlatformAdmin) -> list[dict]:
    rows = db.execute(select(Company).order_by(Company.name)).scalars().all()
    out = []
    for c in rows:
        users = db.execute(select(func.count()).select_from(User).where(User.company_id == c.id)).scalar_one()
        n, spend = db.execute(select(func.count(), func.coalesce(func.sum(Order.total), 0)).where(Order.company_id == c.id, Order.status != "cancelled")).one()
        contracts = db.execute(select(func.count()).select_from(PriceContract).where(PriceContract.company_id == c.id, PriceContract.status == "active")).scalar_one()
        out.append({"id": str(c.id), "name": c.name, "slug": c.slug, "country": c.country, "is_operator": c.is_operator,
                    "is_active": c.is_active, "users": users, "orders": n, "spend": str(spend), "active_contracts": contracts})
    return out


@router.get("/contracts", response_model=list[ContractOut])
def contracts(db: DB, _: PlatformAdmin, company_id: uuid.UUID | None = None) -> list[ContractOut]:
    stmt = select(PriceContract, func.count(PriceTier.id)).outerjoin(PriceTier, PriceTier.contract_id == PriceContract.id).group_by(PriceContract.id)
    if company_id:
        stmt = stmt.where(PriceContract.company_id == company_id)
    return [ContractOut(id=c.id, company_id=c.company_id, name=c.name, status=c.status, valid_from=c.valid_from, valid_to=c.valid_to, tier_count=n)
            for c, n in db.execute(stmt.order_by(PriceContract.valid_from.desc())).all()]


@router.get("/contracts/{contract_id}", response_model=ContractDetailOut)
def contract(contract_id: uuid.UUID, db: DB, _: PlatformAdmin) -> ContractDetailOut:
    c = db.get(PriceContract, contract_id)
    if c is None:
        raise NotFound("Contract not found")
    return contract_detail(db, c)


def _apply_tiers(db: DB, c: PriceContract, body: ContractIn) -> None:
    skus = {t.sku for t in body.tiers}
    prods = {p.sku: p.id for p in db.execute(select(Product).where(Product.sku.in_(skus))).scalars()}
    missing = skus - set(prods)
    if missing:
        raise ValidationFailed("Unknown SKU(s) in contract", details={"skus": sorted(missing)})
    seen: set[tuple[str, int]] = set()
    for t in body.tiers:
        if (t.sku, t.min_qty) in seen:
            raise ValidationFailed(f"Duplicate tier for {t.sku} at quantity {t.min_qty}")
        seen.add((t.sku, t.min_qty))
    c.tiers.clear()
    db.flush()
    for t in body.tiers:
        c.tiers.append(PriceTier(product_id=prods[t.sku], min_qty=t.min_qty, unit_price=t.unit_price))


def _check_contract(body: ContractIn, db: DB) -> None:
    if body.status not in {s.value for s in ContractStatus}:
        raise ValidationFailed("Invalid contract status")
    if body.valid_to and body.valid_to < body.valid_from:
        raise ValidationFailed("valid_to must not precede valid_from")
    if db.get(Company, body.company_id) is None:
        raise ValidationFailed("Unknown company")


@router.post("/contracts", response_model=ContractDetailOut, status_code=201)
def create_contract(body: ContractIn, db: DB, admin: PlatformAdmin) -> ContractDetailOut:
    _check_contract(body, db)
    c = PriceContract(company_id=body.company_id, name=body.name, status=body.status, valid_from=body.valid_from, valid_to=body.valid_to)
    db.add(c)
    db.flush()
    _apply_tiers(db, c, body)
    audit(db, action="contract.created", entity_type="contract", entity_id=c.id, company_id=c.company_id, actor=admin, detail={"name": c.name, "tiers": len(body.tiers)})
    db.commit()
    return contract_detail(db, c)


@router.put("/contracts/{contract_id}", response_model=ContractDetailOut)
def update_contract(contract_id: uuid.UUID, body: ContractIn, db: DB, admin: PlatformAdmin) -> ContractDetailOut:
    c = db.get(PriceContract, contract_id)
    if c is None:
        raise NotFound("Contract not found")
    _check_contract(body, db)
    c.name, c.status, c.valid_from, c.valid_to = body.name, body.status, body.valid_from, body.valid_to
    _apply_tiers(db, c, body)
    audit(db, action="contract.updated", entity_type="contract", entity_id=c.id, company_id=c.company_id, actor=admin, detail={"name": c.name, "tiers": len(body.tiers)})
    db.commit()
    return contract_detail(db, c)


# ---------------------------------------------------------------- quotes (all tenants, read-only)
@router.get("/quotes", response_model=Page[QuoteSummary])
def quotes(db: DB, _: PlatformAdmin, status: str | None = None, company_id: uuid.UUID | None = None, page: PageQ = 1, page_size: SizeQ = 20) -> Page[QuoteSummary]:
    stmt = select(Quote, Company.name).join(Company, Company.id == Quote.company_id)
    if status:
        stmt = stmt.where(Quote.status == status)
    if company_id:
        stmt = stmt.where(Quote.company_id == company_id)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.options(selectinload(Quote.lines)).order_by(Quote.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return Page[QuoteSummary](items=[summary_of(db, qt, cn) for qt, cn in rows], total=total, page=page, page_size=page_size)


@router.get("/quotes/{quote_id}", response_model=QuoteOut)
def quote(quote_id: uuid.UUID, db: DB, _: PlatformAdmin) -> QuoteOut:
    qt = db.execute(select(Quote).where(Quote.id == quote_id).options(selectinload(Quote.lines), selectinload(Quote.events))).scalar_one_or_none()
    if qt is None:
        raise NotFound("Quote not found")
    return quote_out(db, None, qt, db.get(Company, qt.company_id).name)  # type: ignore[union-attr]


# ---------------------------------------------------------------- audit, settings, demo
@router.get("/audit", response_model=Page[dict])
def audit_log(db: DB, _: PlatformAdmin, entity_type: str | None = None, action: str | None = None, company_id: uuid.UUID | None = None,
              q: Annotated[str | None, Query(max_length=60)] = None, page: PageQ = 1, page_size: SizeQ = 30) -> Page[dict]:
    stmt = select(AuditLog, Company.name).outerjoin(Company, Company.id == AuditLog.company_id)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if company_id:
        stmt = stmt.where(AuditLog.company_id == company_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(AuditLog.action.ilike(like), AuditLog.actor_label.ilike(like), AuditLog.entity_id.ilike(like)))
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = db.execute(stmt.order_by(AuditLog.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return Page[dict](items=[{"id": str(a.id), "created_at": a.created_at, "actor": a.actor_label, "company": cn, "action": a.action,
                              "entity_type": a.entity_type, "entity_id": a.entity_id, "detail": a.detail} for a, cn in rows],
                      total=total, page=page, page_size=page_size)


@router.get("/settings", response_model=dict, summary="Read-only runtime configuration (no secrets)")
def settings(_: PlatformAdmin) -> dict:
    s = get_settings()
    return {"environment": s.environment, "demo_mode": s.demo_mode, "erp_base_url": s.erp_base_url, "erp_timeout_seconds": s.erp_timeout_seconds,
            "outbox_max_attempts": s.outbox_max_attempts, "outbox_backoff_base_seconds": s.outbox_backoff_base_seconds,
            "outbox_backoff_cap_seconds": s.outbox_backoff_cap_seconds, "reservation_ttl_minutes": s.reservation_ttl_minutes,
            "embedded_worker": s.run_embedded_worker, "jwt_ttl_minutes": s.jwt_ttl_minutes}


@router.post("/demo/reset", response_model=dict, summary="Reset all demo data to the seeded state (demo mode only)")
def demo_reset(db: DB, admin: PlatformAdmin) -> dict:
    if not get_settings().demo_mode:
        raise Forbidden("Demo reset is disabled in this environment", code="DEMO_DISABLED")
    from forge_api.modules.integration.worker import make_client
    from forge_api.seed import reset_demo
    db.close()
    reset_demo()
    try:
        make_client().reset()
        erp = "reset"
    except Exception:  # noqa: BLE001 - the simulator may be down; the API reset still succeeded
        erp = "unreachable"
    return {"status": "ok", "erp_simulator": erp}
