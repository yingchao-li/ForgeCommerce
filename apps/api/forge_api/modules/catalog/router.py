from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query

from forge_api.core.deps import DB, CurrentUser
from forge_api.core.errors import ValidationFailed
from forge_api.core.schemas import Page
from forge_api.modules.catalog import service
from forge_api.modules.catalog.models import Product
from forge_api.modules.catalog.schemas import AvailabilityOut, CategoryOut, ProductOut, TierOut
from forge_api.modules.identity.models import User
from forge_api.modules.inventory.models import InventoryItem
from forge_api.modules.pricing.service import Ladder, load_ladders, pick_price

router = APIRouter(prefix="/catalog", tags=["catalog"])


def _effective_tiers(l: Ladder) -> list[TierOut]:
    points = sorted({1, *[t.min_qty for t in l.list_tiers], *[t.min_qty for t in l.contract_tiers]})
    out: list[TierOut] = []
    for qty in points:
        price = pick_price(l, qty).unit_price
        if not out or out[-1].unit_price != price:
            out.append(TierOut(min_qty=qty, unit_price=price))
    return out


def build_products(db: DB, user: User, rows: list[tuple[Product, InventoryItem | None]]) -> list[ProductOut]:
    ladders = load_ladders(db, user.company_id, [p.id for p, _ in rows])
    out = []
    for p, inv in rows:
        lad = ladders[p.id]
        r = pick_price(lad, 1)
        available = max(0, (inv.on_hand - inv.reserved)) if inv else 0
        status = "out_of_stock" if available <= 0 else ("low_stock" if inv and available <= inv.reorder_level else "in_stock")
        out.append(ProductOut(
            id=p.id, sku=p.sku, name=p.name, brand=p.brand, description=p.description,
            category=CategoryOut.model_validate(p.category), unit=p.unit, specs=p.specs, image_key=p.image_key,
            currency=p.currency, list_price=p.base_price, your_price=r.unit_price, price_source=r.source,
            contract_name=r.contract_name, price_tiers=_effective_tiers(lad),
            availability=AvailabilityOut(status=status, available=available, lead_time_days=p.lead_time_days)))
    return out


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: DB, _: CurrentUser) -> list[CategoryOut]:
    return [CategoryOut.model_validate(c) for c in service.list_categories(db)]


@router.get("/brands", response_model=list[str])
def brands(db: DB, _: CurrentUser) -> list[str]:
    return service.brands(db)


@router.get("/products", response_model=Page[ProductOut], summary="Search, filter and sort the catalogue (prices are per caller)")
def products(db: DB, user: CurrentUser,
             q: Annotated[str | None, Query(max_length=100)] = None,
             category: str | None = None, brand: str | None = None, in_stock: bool | None = None,
             min_price: Annotated[Decimal | None, Query(ge=0)] = None, max_price: Annotated[Decimal | None, Query(ge=0)] = None,
             sort: str = "relevance", page: Annotated[int, Query(ge=1)] = 1,
             page_size: Annotated[int, Query(ge=1, le=100)] = 20) -> Page[ProductOut]:
    rows, total = service.search_products(db, service.ProductQuery(q=q, category_slug=category, brand=brand, in_stock=in_stock,
                                                                   min_price=min_price, max_price=max_price, sort=sort, page=page, page_size=page_size))
    return Page[ProductOut](items=build_products(db, user, rows), total=total, page=page, page_size=page_size)


@router.get("/compare", response_model=list[ProductOut], summary="Side-by-side comparison of 2-4 products")
def compare(db: DB, user: CurrentUser, ids: Annotated[str, Query(description="Comma separated product ids")]) -> list[ProductOut]:
    try:
        pids = list(dict.fromkeys(uuid.UUID(x) for x in ids.split(",") if x.strip()))
    except ValueError as exc:
        raise ValidationFailed("ids must be UUIDs") from exc
    if not 2 <= len(pids) <= 4:
        raise ValidationFailed("Select between 2 and 4 products to compare")
    rows = [service.get_product(db, pid) for pid in pids]
    return build_products(db, user, rows)


@router.get("/products/{product_id}", response_model=ProductOut)
def product_detail(product_id: uuid.UUID, db: DB, user: CurrentUser) -> ProductOut:
    return build_products(db, user, [service.get_product(db, product_id)])[0]
