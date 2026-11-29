from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

from forge_api.core.schemas import ORM


class ContractTierOut(BaseModel):
    product_id: uuid.UUID
    sku: str
    product_name: str
    min_qty: int
    unit_price: Decimal
    list_price: Decimal


class ContractOut(ORM):
    id: uuid.UUID
    company_id: uuid.UUID
    name: str
    status: str
    valid_from: date
    valid_to: date | None
    tier_count: int = 0


class ContractDetailOut(ContractOut):
    tiers: list[ContractTierOut]


class TierIn(BaseModel):
    sku: str
    min_qty: int = Field(ge=1)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class ContractIn(BaseModel):
    company_id: uuid.UUID
    name: str = Field(min_length=2, max_length=200)
    status: str = "active"
    valid_from: date
    valid_to: date | None = None
    tiers: list[TierIn] = Field(max_length=500)
