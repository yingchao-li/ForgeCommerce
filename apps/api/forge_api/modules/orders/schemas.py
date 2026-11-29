from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from forge_api.core.schemas import ORM


class CartItemIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=100_000)


class CartLineOut(BaseModel):
    product_id: uuid.UUID
    sku: str
    name: str
    image_key: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    price_source: str
    contract_name: str | None = None
    available: int
    in_stock: bool


class CartOut(BaseModel):
    lines: list[CartLineOut]
    total: Decimal
    currency: str
    item_count: int


class ShippingAddress(BaseModel):
    company: str = Field(min_length=1, max_length=200)
    street: str = Field(min_length=1, max_length=200)
    postal_code: str = Field(min_length=1, max_length=20)
    city: str = Field(min_length=1, max_length=120)
    country: str = Field(min_length=2, max_length=2)


class CheckoutIn(BaseModel):
    po_reference: str | None = Field(default=None, max_length=64)
    shipping_address: ShippingAddress


class OrderLineOut(ORM):
    product_id: uuid.UUID
    sku: str
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    price_source: str


class OrderEventOut(ORM):
    event_type: str
    detail: str | None
    created_at: datetime


class OrderSummary(BaseModel):
    id: uuid.UUID
    number: str
    status: str
    erp_sync_status: str
    po_reference: str | None
    currency: str
    total: Decimal
    line_count: int
    company_id: uuid.UUID
    company_name: str | None = None
    created_at: datetime


class OrderOut(OrderSummary):
    erp_reference: str | None
    quote_id: uuid.UUID | None
    shipping_address: dict[str, Any]
    placed_by: uuid.UUID
    lines: list[OrderLineOut]
    events: list[OrderEventOut]
