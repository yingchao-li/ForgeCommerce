from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from forge_api.core.schemas import ORM
from forge_api.modules.orders.schemas import ShippingAddress


class QuoteLineIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=100_000)


class QuoteCreate(BaseModel):
    title: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=2000)
    lines: list[QuoteLineIn] = Field(min_length=1, max_length=100)


class QuoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    lines: list[QuoteLineIn] | None = Field(default=None, min_length=1, max_length=100)


class QuoteLineOut(BaseModel):
    product_id: uuid.UUID
    sku: str
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal
    price_source: str


class QuoteEventOut(BaseModel):
    from_status: str | None
    to_status: str
    actor_name: str
    comment: str | None
    created_at: datetime


class QuoteSummary(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    status: str
    total: Decimal
    currency: str
    line_count: int
    created_by: uuid.UUID
    created_by_name: str
    company_id: uuid.UUID
    company_name: str | None = None
    submitted_at: datetime | None
    valid_until: datetime | None
    order_id: uuid.UUID | None
    created_at: datetime


class QuoteOut(QuoteSummary):
    note: str
    rejection_reason: str | None
    lines: list[QuoteLineOut]
    events: list[QuoteEventOut]
    allowed_actions: list[str]


class CommentIn(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class ConvertIn(BaseModel):
    po_reference: str | None = Field(default=None, max_length=64)
    shipping_address: ShippingAddress


class _Unused(ORM):
    pass
