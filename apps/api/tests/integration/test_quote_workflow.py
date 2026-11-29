from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from forge_api.core.types import utcnow
from forge_api.modules.audit.models import AuditLog
from forge_api.modules.catalog.models import Product
from forge_api.modules.quotes.models import Quote
from tests.conftest import SHIP, make_product

API = "/api/v1"


@pytest.fixture
def hero(db):
    return db.execute(select(Product).where(Product.sku == "KD-FC-0750")).scalar_one()


def new_quote(client, auth, product, qty=3, persona="alpha-buyer"):
    r = client.post(f"{API}/quotes", json={"title": "T", "lines": [{"product_id": str(product.id), "quantity": qty}]}, headers=auth(persona))
    assert r.status_code == 201, r.text
    return r.json()


def test_full_happy_path_draft_to_order_with_history_and_audit(client, auth, db, hero):
    buyer, approver = auth("alpha-buyer"), auth("alpha-approver")
    q = new_quote(client, auth, make_product(db, 100, price="200.00"), qty=12)
    assert q["status"] == "draft" and q["allowed_actions"] == ["edit", "submit"]
    q = client.put(f"{API}/quotes/{q['id']}", json={"lines": [{"product_id": q["lines"][0]["product_id"], "quantity": 20}], "note": "bigger"}, headers=buyer).json()
    assert q["lines"][0]["quantity"] == 20 and q["note"] == "bigger"
    q = client.post(f"{API}/quotes/{q['id']}/submit", headers=buyer).json()
    assert q["status"] == "submitted" and q["allowed_actions"] == []
    assert client.get(f"{API}/quotes/{q['id']}", headers=approver).json()["allowed_actions"] == ["start_review"]
    q = client.post(f"{API}/quotes/{q['id']}/start-review", headers=approver).json()
    q = client.post(f"{API}/quotes/{q['id']}/approve", json={"comment": "ok"}, headers=approver).json()
    assert q["status"] == "approved" and q["valid_until"]
    r = client.post(f"{API}/quotes/{q['id']}/convert", json={"po_reference": "PO-9", "shipping_address": SHIP}, headers=buyer)
    assert r.status_code == 201
    order = r.json()
    assert order["quote_id"] == q["id"] and order["po_reference"] == "PO-9" and Decimal(order["total"]) == Decimal(q["total"])
    done = client.get(f"{API}/quotes/{q['id']}", headers=buyer).json()
    assert done["status"] == "converted" and done["order_id"] == order["id"]
    assert [e["to_status"] for e in done["events"]] == ["draft", "submitted", "under_review", "approved", "converted"]
    assert done["events"][3]["comment"] == "ok" and done["events"][3]["actor_name"] == "Markus Weber"
    actions = {a.action for a in db.execute(select(AuditLog).where(AuditLog.entity_id == q["id"])).scalars()}
    assert {"quote.created", "quote.submitted", "quote.review_started", "quote.approved", "quote.converted"} <= actions


def test_conversion_is_idempotent(client, auth, db):
    buyer, approver = auth("alpha-buyer"), auth("alpha-approver")
    p = make_product(db, 50)
    q = new_quote(client, auth, p, 2)
    for step, h in (("submit", buyer), ("start-review", approver), ("approve", approver)):
        assert client.post(f"{API}/quotes/{q['id']}/{step}", headers=h).status_code == 200
    body = {"shipping_address": SHIP}
    r1 = client.post(f"{API}/quotes/{q['id']}/convert", json=body, headers=buyer)
    r2 = client.post(f"{API}/quotes/{q['id']}/convert", json=body, headers=buyer)
    assert (r1.status_code, r2.status_code) == (201, 200) and r1.json()["id"] == r2.json()["id"]
    db.expire_all()
    from forge_api.modules.inventory.models import InventoryItem
    assert db.get(InventoryItem, p.id).on_hand == 48            # stock consumed once


@pytest.mark.parametrize("path,persona_setup,expected", [
    ("approve", "draft", 409), ("start-review", "draft", 409), ("convert", "draft", 409),
    ("approve", "submitted", 409),   # must be under review first
])
def test_invalid_transitions_are_rejected_with_a_clear_code(client, auth, db, path, persona_setup, expected):
    q = new_quote(client, auth, make_product(db, 10))
    if persona_setup == "submitted":
        client.post(f"{API}/quotes/{q['id']}/submit", headers=auth("alpha-buyer"))
    body = {"shipping_address": SHIP} if path == "convert" else None
    r = client.post(f"{API}/quotes/{q['id']}/{path}", json=body, headers=auth("alpha-approver"))
    assert r.status_code == expected and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_rejection_requires_a_reason_and_is_terminal(client, auth, db):
    buyer, approver = auth("alpha-buyer"), auth("alpha-approver")
    q = new_quote(client, auth, make_product(db, 10))
    client.post(f"{API}/quotes/{q['id']}/submit", headers=buyer)
    client.post(f"{API}/quotes/{q['id']}/start-review", headers=approver)
    assert client.post(f"{API}/quotes/{q['id']}/reject", json={"reason": ""}, headers=approver).status_code == 422
    r = client.post(f"{API}/quotes/{q['id']}/reject", json={"reason": "Over budget this quarter"}, headers=approver).json()
    assert r["status"] == "rejected" and r["rejection_reason"] == "Over budget this quarter"
    assert client.post(f"{API}/quotes/{q['id']}/approve", headers=approver).json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert client.put(f"{API}/quotes/{q['id']}", json={"title": "x"}, headers=buyer).json()["error"]["code"] == "QUOTE_NOT_EDITABLE"


def test_only_the_author_can_edit_or_submit_a_draft(client, auth, db):
    q = new_quote(client, auth, make_product(db, 10), persona="alpha-buyer")
    assert client.put(f"{API}/quotes/{q['id']}", json={"title": "x"}, headers=auth("alpha-approver")).status_code == 403
    assert client.post(f"{API}/quotes/{q['id']}/submit", headers=auth("alpha-approver")).status_code == 403


def test_approved_prices_are_protected_from_later_contract_changes(client, auth, db):
    p = make_product(db, 100, price="100.00")
    buyer, approver = auth("alpha-buyer"), auth("alpha-approver")
    q = new_quote(client, auth, p, 2)
    price_at_quote = q["lines"][0]["unit_price"]
    for step, h in (("submit", buyer), ("start-review", approver), ("approve", approver)):
        client.post(f"{API}/quotes/{q['id']}/{step}", headers=h)
    client.patch(f"{API}/admin/products/{p.id}", json={"base_price": "999.00"}, headers=auth("platform-operator"))
    order = client.post(f"{API}/quotes/{q['id']}/convert", json={"shipping_address": SHIP}, headers=buyer).json()
    assert order["lines"][0]["unit_price"] == price_at_quote and order["lines"][0]["price_source"] == "quote"


def test_expired_quote_cannot_be_converted(client, auth, db):
    buyer, approver = auth("alpha-buyer"), auth("alpha-approver")
    q = new_quote(client, auth, make_product(db, 10))
    for step, h in (("submit", buyer), ("start-review", approver), ("approve", approver)):
        client.post(f"{API}/quotes/{q['id']}/{step}", headers=h)
    row = db.get(Quote, uuid.UUID(q["id"]))
    row.valid_until = utcnow() - timedelta(days=1)
    db.commit()
    r = client.post(f"{API}/quotes/{q['id']}/convert", json={"shipping_address": SHIP}, headers=buyer)
    assert r.status_code == 409 and r.json()["error"]["code"] == "QUOTE_EXPIRED"


def test_concurrent_approvals_have_exactly_one_winner(client, auth, db, app):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from fastapi.testclient import TestClient
    buyer, approver, admin = auth("alpha-buyer"), auth("alpha-approver"), auth("alpha-admin")
    q = new_quote(client, auth, make_product(db, 10))
    client.post(f"{API}/quotes/{q['id']}/submit", headers=buyer)
    client.post(f"{API}/quotes/{q['id']}/start-review", headers=approver)
    barrier = threading.Barrier(2)

    def decide(args):
        path, h, body = args
        barrier.wait()
        with TestClient(app) as c:
            return c.post(f"{API}/quotes/{q['id']}/{path}", json=body, headers=h).status_code

    with ThreadPoolExecutor(2) as ex:
        codes = list(ex.map(decide, [("approve", approver, {}), ("reject", admin, {"reason": "nope nope"})]))
    assert sorted(codes) == [200, 409]
    final = client.get(f"{API}/quotes/{q['id']}", headers=buyer).json()
    assert final["status"] in ("approved", "rejected") and len([e for e in final["events"] if e["to_status"] in ("approved", "rejected")]) == 1


def test_cart_can_become_a_draft_quote(client, auth, db, hero):
    h = auth("alpha-buyer")
    client.delete(f"{API}/cart", headers=h)
    client.put(f"{API}/cart/items", json={"product_id": str(hero.id), "quantity": 4}, headers=h)
    r = client.post(f"{API}/cart/request-quote", headers=h)
    assert r.status_code == 201 and r.json()["status"] == "draft" and r.json()["lines"][0]["quantity"] == 4
    assert client.get(f"{API}/cart", headers=h).json()["lines"] == []
