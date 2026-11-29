"""Events pushed by the ERP (acknowledgements, status updates) and the delta-based inventory sync."""
from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from forge_api.core.errors import Conflict, ValidationFailed
from forge_api.modules.audit.models import record as audit
from forge_api.modules.catalog.models import Product
from forge_api.modules.integration.erp_client import ErpClient
from forge_api.modules.inventory import service as inventory
from forge_api.modules.orders import service as orders
from forge_api.platform.outbox import InboundEvent, IntegrationState

log = logging.getLogger("forge.inbound")

STATUS_BY_EVENT = {"order.acknowledged": "processing", "order.shipped": "shipped", "order.delivered": "delivered"}


def handle_event(db: Session, raw_body: bytes) -> str:
    """Idempotent: the (event_id) primary key is a dedupe ledger. Returns 'applied' | 'duplicate' | 'ignored'."""
    try:
        evt: dict[str, Any] = json.loads(raw_body)
        event_id, etype, data = str(evt["event_id"]), str(evt["type"]), dict(evt.get("data", {}))
    except (ValueError, KeyError, TypeError) as exc:
        raise ValidationFailed("Malformed ERP event") from exc
    if etype not in STATUS_BY_EVENT:
        raise ValidationFailed(f"Unsupported event type '{etype}'")

    inserted = db.execute(pg_insert(InboundEvent).values(event_id=event_id, event_type=etype, outcome="applied")
                          .on_conflict_do_nothing(index_elements=["event_id"]).returning(InboundEvent.event_id)).first()
    if inserted is None:
        log.info("duplicate erp event", extra={"ctx": {"event_id": event_id}})
        return "duplicate"
    outcome = orders.apply_erp_status(db, str(data.get("order_number", "")), STATUS_BY_EVENT[etype], data.get("erp_order_id"))
    if outcome != "applied":
        db.execute(update(InboundEvent).where(InboundEvent.event_id == event_id).values(outcome=outcome))
    return outcome


def sync_inventory(db: Session, client: ErpClient) -> dict[str, int]:
    """Pull goods-receipt / adjustment deltas after our cursor. Each change is applied at most once (external_id)."""
    cursor_row = db.get(IntegrationState, "erp_inventory_cursor")
    cursor = int(cursor_row.value) if cursor_row else 0
    changes = client.inventory_changes(cursor)
    applied = skipped = failed = 0
    max_id = cursor
    for ch in sorted(changes, key=lambda c: c["change_id"]):
        product_id = db.execute(select(Product.id).where(Product.sku == ch["sku"])).scalar_one_or_none()
        max_id = max(max_id, int(ch["change_id"]))
        if product_id is None:
            skipped += 1
            continue
        try:
            with db.begin_nested():
                ok = inventory.adjust(db, product_id=product_id, delta=int(ch["delta"]), reason=ch.get("reason", "ERP adjustment"),
                                      source="erp", external_id=str(ch["change_id"]))
            applied += int(ok)
            skipped += int(not ok)
        except Conflict:
            failed += 1
    if cursor_row:
        cursor_row.value = str(max_id)
    else:
        db.add(IntegrationState(key="erp_inventory_cursor", value=str(max_id)))
    audit(db, action="erp.inventory_synced", entity_type="inventory", entity_id="erp", company_id=None,
          detail={"applied": applied, "skipped": skipped, "failed": failed, "cursor": max_id})
    return {"applied": applied, "skipped": skipped, "failed": failed, "cursor": max_id}
