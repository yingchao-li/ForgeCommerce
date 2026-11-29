from __future__ import annotations

import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from forge_api.core.deps import DB, TenantUser
from forge_api.core.errors import Forbidden, NotFound
from forge_api.modules.catalog.models import Product
from forge_api.modules.pricing.models import PriceContract, PriceTier
from forge_api.modules.pricing.schemas import ContractDetailOut, ContractOut, ContractTierOut

router = APIRouter(tags=["pricing"])


def contract_detail(db: DB, c: PriceContract) -> ContractDetailOut:
    rows = db.execute(select(PriceTier, Product).join(Product, Product.id == PriceTier.product_id)
                      .where(PriceTier.contract_id == c.id).order_by(Product.sku, PriceTier.min_qty)).all()
    tiers = [ContractTierOut(product_id=p.id, sku=p.sku, product_name=p.name, min_qty=t.min_qty, unit_price=t.unit_price,
                             list_price=p.base_price) for t, p in rows]
    return ContractDetailOut(id=c.id, company_id=c.company_id, name=c.name, status=c.status, valid_from=c.valid_from,
                             valid_to=c.valid_to, tier_count=len(tiers), tiers=tiers)


@router.get("/companies/{company_id}/contracts", response_model=list[ContractOut], summary="Negotiated price contracts of the caller's company")
def company_contracts(company_id: uuid.UUID, user: TenantUser, db: DB) -> list[ContractOut]:
    if company_id != user.company_id:
        raise Forbidden("You do not have access to this company's pricing", code="CROSS_TENANT_FORBIDDEN")
    rows = db.execute(
        select(PriceContract, func.count(PriceTier.id)).outerjoin(PriceTier, PriceTier.contract_id == PriceContract.id)
        .where(PriceContract.company_id == user.company_id).group_by(PriceContract.id).order_by(PriceContract.valid_from.desc())).all()
    return [ContractOut(id=c.id, company_id=c.company_id, name=c.name, status=c.status, valid_from=c.valid_from,
                        valid_to=c.valid_to, tier_count=n) for c, n in rows]


@router.get("/contracts/{contract_id}", response_model=ContractDetailOut)
def contract(contract_id: uuid.UUID, user: TenantUser, db: DB) -> ContractDetailOut:
    c = db.execute(select(PriceContract).where(PriceContract.id == contract_id, PriceContract.company_id == user.company_id)).scalar_one_or_none()
    if c is None:
        raise NotFound("Contract not found")  # identical answer for 'does not exist' and 'belongs to another tenant'
    return contract_detail(db, c)
