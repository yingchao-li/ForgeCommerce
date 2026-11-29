from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from forge_api.core.db import Base
from forge_api.core.types import created_at_col, enum_check, uuid_pk


class ContractStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    EXPIRED = "expired"


class PriceContract(Base):
    __tablename__ = "price_contracts"
    __table_args__ = (enum_check("status", ContractStatus, "status_valid"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    company_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("companies.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16), default=ContractStatus.ACTIVE.value)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = created_at_col()
    tiers: Mapped[list[PriceTier]] = relationship(back_populates="contract", cascade="all, delete-orphan")


class PriceTier(Base):
    """contract_id IS NULL => public list-price tier; otherwise a negotiated contract tier."""
    __tablename__ = "price_tiers"
    __table_args__ = (
        CheckConstraint("min_qty >= 1", name="min_qty_pos"),
        CheckConstraint("unit_price >= 0", name="unit_price_nonneg"),
        Index("uq_tier_contract", "product_id", "contract_id", "min_qty", unique=True,
              postgresql_where=text("contract_id IS NOT NULL")),
        Index("uq_tier_list", "product_id", "min_qty", unique=True, postgresql_where=text("contract_id IS NULL")),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    product_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("products.id"), index=True)
    contract_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("price_contracts.id", ondelete="CASCADE"), nullable=True, index=True)
    min_qty: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    contract: Mapped[PriceContract | None] = relationship(back_populates="tiers")
