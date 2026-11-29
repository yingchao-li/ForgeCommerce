"""Authoritative price resolution. Browsers never compute prices; they only display what this module returns.

Rules (documented in ADR-0003):
  1. A product's *contract ladder* applies when the company has an active, in-window contract with tiers for it
     and the requested quantity reaches the contract's smallest tier.
  2. Otherwise the public *list ladder* applies (price tiers without a contract).
  3. Otherwise the product's base price.
  When several active contracts cover a product, the one with the latest valid_from wins (deterministic).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from forge_api.core.money import q
from forge_api.modules.catalog.models import Product
from forge_api.modules.pricing.models import ContractStatus, PriceContract, PriceTier


@dataclass(frozen=True)
class Tier:
    min_qty: int
    unit_price: Decimal


@dataclass
class Ladder:
    base_price: Decimal
    list_tiers: list[Tier] = field(default_factory=list)
    contract_tiers: list[Tier] = field(default_factory=list)
    contract_id: uuid.UUID | None = None
    contract_name: str | None = None


@dataclass(frozen=True)
class ResolvedPrice:
    unit_price: Decimal
    source: str  # 'contract' | 'list_tier' | 'list'
    contract_id: uuid.UUID | None = None
    contract_name: str | None = None


def _best(tiers: list[Tier], qty: int) -> Tier | None:
    eligible = [t for t in tiers if t.min_qty <= qty]
    return max(eligible, key=lambda t: t.min_qty) if eligible else None


def pick_price(ladder: Ladder, qty: int) -> ResolvedPrice:
    """Pure function: no I/O, fully unit-testable."""
    if qty < 1:
        raise ValueError("quantity must be >= 1")
    t = _best(ladder.contract_tiers, qty)
    if t:
        return ResolvedPrice(q(t.unit_price), "contract", ladder.contract_id, ladder.contract_name)
    t = _best(ladder.list_tiers, qty)
    if t:
        return ResolvedPrice(q(t.unit_price), "list_tier")
    return ResolvedPrice(q(ladder.base_price), "list")


def load_ladders(db: Session, company_id: uuid.UUID, product_ids: list[uuid.UUID], on: date | None = None) -> dict[uuid.UUID, Ladder]:
    on = on or datetime.now(UTC).date()
    if not product_ids:
        return {}
    products = db.execute(select(Product.id, Product.base_price).where(Product.id.in_(product_ids))).all()
    ladders = {pid: Ladder(base_price=bp) for pid, bp in products}

    for pid, mq, price in db.execute(
        select(PriceTier.product_id, PriceTier.min_qty, PriceTier.unit_price)
        .where(PriceTier.contract_id.is_(None), PriceTier.product_id.in_(product_ids))
    ):
        ladders[pid].list_tiers.append(Tier(mq, price))

    # Tenant isolation: contracts are selected by the CALLER'S company id only.
    rows = db.execute(
        select(PriceTier.product_id, PriceTier.min_qty, PriceTier.unit_price, PriceContract.id, PriceContract.name,
               PriceContract.valid_from)
        .join(PriceContract, PriceContract.id == PriceTier.contract_id)
        .where(
            PriceContract.company_id == company_id,
            PriceContract.status == ContractStatus.ACTIVE.value,
            PriceContract.valid_from <= on,
            or_(PriceContract.valid_to.is_(None), PriceContract.valid_to >= on),
            PriceTier.product_id.in_(product_ids),
        )
    ).all()
    winner: dict[uuid.UUID, tuple[date, uuid.UUID]] = {}
    for pid, _mq, _price, cid, _name, vf in rows:
        cur = winner.get(pid)
        if cur is None or (vf, cid) > cur:
            winner[pid] = (vf, cid)
    for pid, mq, price, cid, name, _vf in rows:
        if winner[pid][1] == cid:
            lad = ladders[pid]
            lad.contract_id, lad.contract_name = cid, name
            lad.contract_tiers.append(Tier(mq, price))
    return ladders


def resolve_price(db: Session, company_id: uuid.UUID, product_id: uuid.UUID, qty: int, on: date | None = None) -> ResolvedPrice:
    ladders = load_ladders(db, company_id, [product_id], on)
    return pick_price(ladders[product_id], qty)


# keep `and_` import used for future composite filters
__all__ = ["Ladder", "ResolvedPrice", "Tier", "and_", "load_ladders", "pick_price", "resolve_price"]
