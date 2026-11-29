from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from forge_api.core.schemas import ORM


class CategoryOut(ORM):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    slug: str


class TierOut(BaseModel):
    min_qty: int
    unit_price: Decimal


class AvailabilityOut(BaseModel):
    status: str  # in_stock | low_stock | out_of_stock
    available: int
    lead_time_days: int


class ProductOut(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    brand: str
    description: str
    category: CategoryOut
    unit: str
    specs: dict[str, Any]
    image_key: str
    currency: str
    list_price: Decimal
    your_price: Decimal
    price_source: str  # list | list_tier | contract
    contract_name: str | None = None
    price_tiers: list[TierOut]
    availability: AvailabilityOut


class ProductCreate(BaseModel):
    sku: str = Field(min_length=3, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    brand: str = Field(min_length=1, max_length=80)
    description: str = ""
    category_id: uuid.UUID
    base_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    unit: str = "pc"
    lead_time_days: int = Field(default=3, ge=0, le=365)
    specs: dict[str, Any] = {}
    image_key: str = "generic"
    initial_stock: int = Field(default=0, ge=0)


class ProductPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    base_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    lead_time_days: int | None = Field(default=None, ge=0, le=365)
    is_active: bool | None = None
