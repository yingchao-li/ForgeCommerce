"""Scenario B: a valid order is placed, the ERP goes down, nothing is lost, retries are safe, no duplicate ERP orders,
the admin console shows the state, and the order synchronises after recovery.

The ERP is a REAL HTTP service (tests/conftest.py: erp_server); faults are injected by the simulator itself."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from forge_api.core.db import get_sessionmaker
from forge_api.core.security import sign_body
from forge_api.core.types import utcnow
from forge_api.modules.integration.dispatcher import process_batch
from forge_api.modules.inventory.models import InventoryItem
from forge_api.modules.orders.models import Order
from forge_api.platform.outbox import ErpSyncAttempt, OutboxEvent
from tests.conftest import SHIP, make_product


def place(client, auth, db, qty=2, stock=50, persona="alpha-buyer"):
    product = make_product(db, stock=stock)
    h = auth(persona)
    client.delete("/api/v1/cart", headers=h)
    client.put("/api/v1/cart/items", json={"product_id": str(product.id), "quantity": qty}, headers=h)
    r = client.post("/api/v1/cart/checkout", json={"po_reference": "B-TEST", "shipping_address": SHIP}, headers={**h, "Idempotency-Key": str(uuid.uuid4())})
    assert r.status_code == 201, r.text
    order = r.json()
    ev = db.execute(select(OutboxEvent).where(OutboxEvent.aggregate_id == uuid.UUID(order["id"]))).scalar_one()
    return product, order, ev.id


def run(erp_client, settings, ev_id, at):
    return process_batch(get_sessionmaker(), erp_client, now=at, settings=settings, jitter=0, only_outbox_id=ev_id)


def state(db, order_id, ev_id):
    db.expire_all()
    o, ev = db.get(Order, uuid.UUID(order_id)), db.get(OutboxEvent, ev_id)
    return o, ev


def test_order_survives_erp_outage_retries_with_backoff_and_syncs_after_recovery(client, auth, db, erp, erp_client, settings):
    product, order, ev_id = place(client, auth, db)
    assert order["status"] == "confirmed" and order["erp_sync_status"] == "pending"

    erp.state.faults.configure({"mode": "unavailable"})                      # ERP is down
    t0 = utcnow()
    assert run(erp_client, settings, ev_id, t0).retried == 1

    o, ev = state(db, order["id"], ev_id)
    assert o.status == "confirmed"                                           # local order preserved
    assert o.erp_sync_status == "retrying" and ev.status == "pending" and ev.attempts == 1
    assert "503" in ev.last_error
    assert abs((ev.next_attempt_at - (t0 + timedelta(seconds=2))).total_seconds()) < 0.01   # base backoff 2s
    attempt = db.execute(select(ErpSyncAttempt).where(ErpSyncAttempt.outbox_id == ev_id)).scalar_one()
    assert (attempt.outcome, attempt.http_status) == ("transient_error", 503)
    db.expire_all()
    assert db.get(InventoryItem, product.id).on_hand == 48                    # stock reservation not rolled back

    # not due yet -> the dispatcher leaves it alone (bounded, not hot-looping)
    assert run(erp_client, settings, ev_id, t0 + timedelta(seconds=1)).claimed == 0

    # the admin console shows the synchronisation state
    ops = auth("platform-operator")
    k = client.get("/api/v1/admin/kpis", headers=ops).json()
    assert k["erp_retrying"] >= 1 and k["orders_by_erp_status"]["retrying"] >= 1
    rows = client.get("/api/v1/admin/integration/outbox", params={"status": "pending"}, headers=ops).json()["items"]
    mine = next(r for r in rows if r["order_id"] == order["id"])
    assert mine["attempts"] == 1 and "503" in mine["last_error"]
    assert order["id"] in [x["id"] for x in client.get("/api/v1/admin/orders", params={"erp_status": "retrying"}, headers=ops).json()["items"]]

    # second failure: backoff doubles
    assert run(erp_client, settings, ev_id, t0 + timedelta(seconds=3)).retried == 1
    _, ev = state(db, order["id"], ev_id)
    assert abs((ev.next_attempt_at - (t0 + timedelta(seconds=3 + 4))).total_seconds()) < 0.01

    erp.state.faults.configure({"mode": "none"})                              # ERP recovers
    assert run(erp_client, settings, ev_id, t0 + timedelta(seconds=60)).delivered == 1
    o, ev = state(db, order["id"], ev_id)
    assert o.erp_sync_status == "synced" and o.erp_reference.startswith("ERP-") and ev.status == "delivered"
    assert [a.outcome for a in db.execute(select(ErpSyncAttempt).where(ErpSyncAttempt.outbox_id == ev_id).order_by(ErpSyncAttempt.attempt_no)).scalars()] == ["transient_error", "transient_error", "success"]
    with erp.state.store.conn() as c:
        assert c.execute("select count(*) from purchase_orders").fetchone()[0] == 1   # exactly ONE ERP purchase order
    assert client.get(f"/api/v1/orders/{order['id']}", headers=auth("alpha-buyer")).json()["erp_sync_status"] == "synced"


def test_timeout_after_erp_committed_is_resolved_by_idempotent_replay_not_a_duplicate(client, auth, db, erp, erp_client, settings):
    """The hardest case: the ERP stored the PO but we never saw the response (uncertain completion)."""
    _, order, ev_id = place(client, auth, db)
    erp.state.faults.configure({"mode": "timeout_after_commit", "delay_ms": 1800, "remaining": 1})
    t0 = utcnow()
    assert run(erp_client, settings, ev_id, t0).retried == 1                   # client times out after 1s
    _, ev = state(db, order["id"], ev_id)
    assert "Timeout" in ev.last_error
    with erp.state.store.conn() as c:
        assert c.execute("select count(*) from purchase_orders").fetchone()[0] == 1   # ...but the ERP DID store it

    assert run(erp_client, settings, ev_id, t0 + timedelta(seconds=30)).delivered == 1
    outcomes = [a.outcome for a in db.execute(select(ErpSyncAttempt).where(ErpSyncAttempt.outbox_id == ev_id).order_by(ErpSyncAttempt.attempt_no)).scalars()]
    assert outcomes == ["transient_error", "replay"]                           # recognised as a replay
    with erp.state.store.conn() as c:
        assert c.execute("select count(*) from purchase_orders").fetchone()[0] == 1   # still exactly one
        assert c.execute("select value from counters where name='duplicates_prevented'").fetchone()[0] == 1
    o, _ = state(db, order["id"], ev_id)
    assert o.erp_sync_status == "synced"


def test_retries_are_bounded_then_dead_lettered_and_operator_can_requeue(client, auth, db, erp, erp_client, settings):
    _, order, ev_id = place(client, auth, db)
    erp.state.faults.configure({"mode": "http_500"})
    t0 = utcnow()
    for offset in (0, 3, 10):
        assert run(erp_client, settings, ev_id, t0 + timedelta(seconds=offset)).retried == 1
    assert run(erp_client, settings, ev_id, t0 + timedelta(seconds=40)).dead == 1       # 4th attempt = max_attempts
    o, ev = state(db, order["id"], ev_id)
    assert ev.status == "dead" and ev.attempts == 4 and o.erp_sync_status == "failed" and o.status == "confirmed"
    assert run(erp_client, settings, ev_id, t0 + timedelta(hours=1)).claimed == 0       # dead events are not retried automatically

    ops = auth("platform-operator")
    assert client.get("/api/v1/admin/kpis", headers=ops).json()["failed_erp_syncs"] >= 1
    assert client.post(f"/api/v1/admin/integration/outbox/{ev_id}/retry", headers=ops).json()["status"] == "pending"
    assert client.post(f"/api/v1/admin/integration/outbox/{ev_id}/retry", headers=ops).status_code == 409   # only dead events

    erp.state.faults.configure({"mode": "none"})
    delivered = 0
    for _ in range(10):                                   # the dispatcher works through the queue FIFO in batches, like a real worker
        delivered += client.post("/api/v1/admin/integration/process", headers=ops).json()["delivered"]
        if state(db, order["id"], ev_id)[0].erp_sync_status == "synced":
            break
    assert delivered >= 1
    o, _ = state(db, order["id"], ev_id)
    assert o.erp_sync_status == "synced"


def test_permanent_4xx_is_dead_lettered_immediately(client, auth, db, erp, erp_client, settings):
    _, order, ev_id = place(client, auth, db)
    ev = db.get(OutboxEvent, ev_id)
    ev.payload = {**ev.payload, "lines": []}                                            # ERP will answer 422
    db.commit()
    assert run(erp_client, settings, ev_id, utcnow()).dead == 1
    o, ev = state(db, order["id"], ev_id)
    assert ev.attempts == 1 and ev.status == "dead" and o.erp_sync_status == "failed"


def test_worker_crash_is_recovered_when_the_lease_expires(client, auth, db, erp, erp_client, settings):
    _, order, ev_id = place(client, auth, db)
    ev = db.get(OutboxEvent, ev_id)
    ev.status, ev.locked_until, ev.attempts = "in_progress", utcnow() - timedelta(minutes=5), 1  # worker died mid-flight
    db.commit()
    assert run(erp_client, settings, ev_id, utcnow()).delivered == 1
    o, _ = state(db, order["id"], ev_id)
    assert o.erp_sync_status == "synced"


def test_erp_deduplicates_on_idempotency_key_and_order_number(erp, erp_client):
    payload = {"order_number": f"SO-{uuid.uuid4().hex[:6]}", "lines": [{"sku": "X", "quantity": 1}]}
    first = erp_client.post_purchase_order(payload, "key-1")
    again = erp_client.post_purchase_order(payload, "key-1")
    assert (first.status_code, first.replay, again.status_code, again.replay) == (201, False, 200, True)
    assert first.body["erp_order_id"] == again.body["erp_order_id"]
    from forge_api.modules.integration.erp_client import ErpPermanentError
    with pytest.raises(ErpPermanentError):
        erp_client.post_purchase_order(payload, "different-key")


def test_cancel_before_erp_handoff_restores_stock_and_cancels_the_outbox_event(client, auth, db, erp, erp_client, settings):
    product, order, ev_id = place(client, auth, db, qty=4, stock=10)
    r = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth("alpha-buyer"))
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    o, ev = state(db, order["id"], ev_id)
    assert ev.status == "cancelled" and db.get(InventoryItem, product.id).on_hand == 10
    assert run(erp_client, settings, ev_id, utcnow()).claimed == 0
    assert client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth("alpha-buyer")).status_code == 409


def test_cancel_after_erp_handoff_is_refused(client, auth, db, erp, erp_client, settings):
    _, order, ev_id = place(client, auth, db)
    assert run(erp_client, settings, ev_id, utcnow()).delivered == 1
    r = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth("alpha-buyer"))
    assert r.status_code == 409


# ------------------------------------------------------------ inbound ERP events
def signed(client, settings, event, secret=None, body=None):
    raw = body if body is not None else json.dumps(event).encode()
    return client.post("/api/v1/integration/erp/events", content=raw,
                       headers={"X-Forge-Signature": sign_body(secret or settings.erp_callback_secret, raw), "Content-Type": "application/json"})


def ev_(order_number, kind, erp="ERP-1"):
    return {"event_id": f"evt-{order_number}-{kind}", "type": kind, "occurred_at": "2026-01-01T00:00:00Z", "data": {"order_number": order_number, "erp_order_id": erp}}


def test_duplicate_erp_events_are_applied_once(client, auth, db, settings):
    _, order, _ = place(client, auth, db)
    e = ev_(order["number"], "order.acknowledged", "ERP-ABC123")
    assert signed(client, settings, e).json() == {"status": "applied"}
    assert signed(client, settings, e).json() == {"status": "duplicate"}      # same event delivered again: 200, no effect
    assert signed(client, settings, e).status_code == 200
    got = client.get(f"/api/v1/orders/{order['id']}", headers=auth("alpha-buyer")).json()
    assert got["status"] == "processing" and got["erp_reference"] == "ERP-ABC123"
    assert [x["event_type"] for x in got["events"]].count("order.processing") == 1


def test_out_of_order_erp_events_never_regress_an_order(client, auth, db, settings):
    _, order, _ = place(client, auth, db)
    assert signed(client, settings, ev_(order["number"], "order.delivered")).json() == {"status": "applied"}
    assert signed(client, settings, ev_(order["number"], "order.acknowledged")).json() == {"status": "ignored"}   # late ack
    assert client.get(f"/api/v1/orders/{order['id']}", headers=auth("alpha-buyer")).json()["status"] == "delivered"


def test_inbound_events_require_a_valid_signature_and_a_known_order(client, auth, db, settings):
    _, order, _ = place(client, auth, db)
    e = ev_(order["number"], "order.shipped")
    assert signed(client, settings, e, secret="wrong").status_code == 401
    assert client.post("/api/v1/integration/erp/events", json=e).status_code == 401                 # unsigned
    assert signed(client, settings, ev_("SO-0000-DOESNOTEXIST", "order.shipped")).status_code == 404
    assert signed(client, settings, ev_(order["number"], "order.exploded")).status_code == 422
    assert signed(client, settings, None, body=b"not json").status_code == 422
    # a failed event must not poison the dedupe ledger: the same event id can succeed once the cause is fixed
    assert signed(client, settings, ev_("SO-0000-DOESNOTEXIST", "order.shipped")).status_code == 404


def test_inventory_sync_applies_each_erp_receipt_exactly_once(client, auth, db, erp, erp_client):
    product = make_product(db, stock=5)
    erp_client.goods_receipt(product.sku, 7)
    erp_client.goods_receipt("UNKNOWN-SKU", 3)
    ops = auth("platform-operator")
    first = client.post("/api/v1/admin/integration/inventory-sync", headers=ops).json()
    again = client.post("/api/v1/admin/integration/inventory-sync", headers=ops).json()
    db.expire_all()
    assert db.get(InventoryItem, product.id).on_hand == 12
    assert first["applied"] == 1 and first["skipped"] == 1 and again["applied"] == 0
