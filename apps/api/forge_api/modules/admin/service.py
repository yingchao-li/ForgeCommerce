"""Executive KPIs: every number is an aggregate over live tables. Nothing is hard-coded or randomly generated."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from forge_api.core.money import q
from forge_api.core.types import utcnow
from forge_api.modules.inventory.models import InventoryItem
from forge_api.modules.orders.models import Order
from forge_api.modules.pricing.models import ContractStatus, PriceContract
from forge_api.modules.quotes.models import Quote
from forge_api.platform.outbox import OutboxEvent, OutboxStatus


def kpis(db: Session, trend_days: int = 30) -> dict:
    since = utcnow() - timedelta(days=trend_days)
    live = Order.status != "cancelled"
    today = utcnow().date()
    total_orders = db.execute(select(func.count()).select_from(Order)).scalar_one()
    value = db.execute(select(func.coalesce(func.sum(Order.total), 0)).where(live)).scalar_one()
    pending_approvals = db.execute(select(func.count()).select_from(Quote).where(Quote.status.in_(["submitted", "under_review"]))).scalar_one()
    low_stock = db.execute(select(func.count()).select_from(InventoryItem).where(InventoryItem.on_hand - InventoryItem.reserved <= InventoryItem.reorder_level)).scalar_one()
    failed_sync = db.execute(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == OutboxStatus.DEAD.value)).scalar_one()
    retrying = db.execute(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status.in_([OutboxStatus.PENDING.value, OutboxStatus.IN_PROGRESS.value]), OutboxEvent.attempts > 0)).scalar_one()
    queued = db.execute(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status.in_([OutboxStatus.PENDING.value, OutboxStatus.IN_PROGRESS.value]))).scalar_one()
    active_contracts = db.execute(select(func.count()).select_from(PriceContract).where(
        PriceContract.status == ContractStatus.ACTIVE.value, PriceContract.valid_from <= today,
        (PriceContract.valid_to.is_(None)) | (PriceContract.valid_to >= today))).scalar_one()
    trend = db.execute(select(func.date_trunc("day", Order.created_at).label("d"), func.count(), func.coalesce(func.sum(Order.total), 0))
                       .where(live, Order.created_at >= since).group_by("d").order_by("d")).all()
    by_status = dict(db.execute(select(Order.status, func.count()).group_by(Order.status)).all())
    by_erp = dict(db.execute(select(Order.erp_sync_status, func.count()).group_by(Order.erp_sync_status)).all())
    return {
        "total_orders": total_orders, "procurement_value": str(q(Decimal(value))), "pending_approvals": pending_approvals,
        "low_stock_items": low_stock, "failed_erp_syncs": failed_sync, "erp_retrying": retrying, "erp_queue_depth": queued,
        "active_contracts": active_contracts, "orders_by_status": by_status, "orders_by_erp_status": by_erp,
        "trend": [{"day": d.date().isoformat(), "orders": n, "value": str(q(Decimal(v)))} for d, n, v in trend],
    }
