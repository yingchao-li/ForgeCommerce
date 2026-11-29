from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from forge_api.core.schemas import ORM


class ReservationIn(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(ge=1, le=100_000)


class ReservationOut(ORM):
    id: uuid.UUID
    product_id: uuid.UUID
    quantity: int
    status: str
    expires_at: datetime | None
    created_at: datetime


class StockRow(BaseModel):
    product_id: uuid.UUID
    sku: str
    name: str
    category: str
    on_hand: int
    reserved: int
    available: int
    reorder_level: int
    low_stock: bool


class AdjustIn(BaseModel):
    delta: int = Field(ge=-100_000, le=100_000)
    reason: str = Field(min_length=3, max_length=200)
