from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from forge_api.core.errors import NotFound, ValidationFailed
from forge_api.modules.catalog.models import Category, Product
from forge_api.modules.inventory.models import InventoryItem

SORTS: dict[str, list[Any]] = {
    "relevance": [Product.name.asc()],
    "name": [Product.name.asc()],
    "price_asc": [Product.base_price.asc(), Product.name.asc()],
    "price_desc": [Product.base_price.desc(), Product.name.asc()],
    "newest": [Product.created_at.desc(), Product.name.asc()],
}


@dataclass
class ProductQuery:
    q: str | None = None
    category_slug: str | None = None
    brand: str | None = None
    in_stock: bool | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    sort: str = "relevance"
    page: int = 1
    page_size: int = 20


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


def _category_ids(db: Session, slug: str) -> list[uuid.UUID]:
    root = db.execute(select(Category).where(Category.slug == slug)).scalar_one_or_none()
    if root is None:
        raise NotFound("Category not found")
    ids = [root.id]
    ids += list(db.execute(select(Category.id).where(Category.parent_id == root.id)).scalars())
    return ids


def search_products(db: Session, pq: ProductQuery) -> tuple[list[tuple[Product, InventoryItem | None]], int]:
    if pq.sort not in SORTS:
        raise ValidationFailed(f"Unknown sort '{pq.sort}'", details={"allowed": sorted(SORTS)})
    stmt: Select = select(Product, InventoryItem).outerjoin(InventoryItem, InventoryItem.product_id == Product.id).where(Product.is_active.is_(True))
    if pq.q:
        like = f"%{_escape_like(pq.q.strip())}%"
        stmt = stmt.where(or_(Product.name.ilike(like, escape="\\"), Product.sku.ilike(like, escape="\\"),
                              Product.brand.ilike(like, escape="\\"), Product.description.ilike(like, escape="\\")))
    if pq.category_slug:
        stmt = stmt.where(Product.category_id.in_(_category_ids(db, pq.category_slug)))
    if pq.brand:
        stmt = stmt.where(Product.brand == pq.brand)
    if pq.in_stock:
        stmt = stmt.where(InventoryItem.on_hand - InventoryItem.reserved > 0)
    if pq.min_price is not None:
        stmt = stmt.where(Product.base_price >= pq.min_price)
    if pq.max_price is not None:
        stmt = stmt.where(Product.base_price <= pq.max_price)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    stmt = stmt.order_by(*SORTS[pq.sort]).limit(pq.page_size).offset((pq.page - 1) * pq.page_size)
    return [(p, i) for p, i in db.execute(stmt).all()], total


def get_product(db: Session, product_id: uuid.UUID) -> tuple[Product, InventoryItem | None]:
    row = db.execute(select(Product, InventoryItem).outerjoin(InventoryItem, InventoryItem.product_id == Product.id)
                     .where(Product.id == product_id, Product.is_active.is_(True))).first()
    if row is None:
        raise NotFound("Product not found")
    return row[0], row[1]


def list_categories(db: Session) -> list[Category]:
    return list(db.execute(select(Category).order_by(Category.sort_order, Category.name)).scalars())


def brands(db: Session) -> list[str]:
    return list(db.execute(select(Product.brand).where(Product.is_active.is_(True)).distinct().order_by(Product.brand)).scalars())
