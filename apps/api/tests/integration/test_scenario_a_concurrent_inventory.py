"""Scenario A: two customers race for the last unit. Exactly one wins, the other gets a clear 409, the database stays consistent.

Every test releases N threads at the same instant through a Barrier, each with its OWN database session/connection,
so the race is decided by PostgreSQL row locking, not by Python scheduling."""
from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from forge_api.core.db import get_sessionmaker
from forge_api.core.errors import InsufficientStock
from forge_api.modules.inventory import service as inventory
from forge_api.modules.inventory.models import InventoryItem, Reservation
from forge_api.modules.orders import service as orders
from forge_api.modules.orders.models import Order
from tests.conftest import SHIP, make_product, user_by_email

pytestmark = pytest.mark.concurrency

LENA = "lena.hoffmann@alpha-automation.example"
JAN = "jan.devries@beta-industrial.example"


def race(n: int, fn):
    barrier = threading.Barrier(n)

    def run(i: int):
        barrier.wait()
        return fn(i)
    with ThreadPoolExecutor(n) as ex:
        return list(ex.map(run, range(n)))


def stock_of(db, pid):
    db.expire_all()
    i = db.get(InventoryItem, pid)
    return i.on_hand, i.reserved


def test_last_unit_service_level_exactly_one_reservation_succeeds(db):
    product = make_product(db, stock=1)
    users = [user_by_email(db, LENA), user_by_email(db, JAN)]

    def attempt(i):
        with get_sessionmaker()() as s:
            try:
                inventory.reserve(s, product_id=product.id, quantity=1, company_id=users[i].company_id, user_id=users[i].id)
                s.commit()
                return "reserved"
            except InsufficientStock as exc:
                s.rollback()
                return exc.details["available"]

    results = race(2, attempt)
    assert sorted(map(str, results)) == ["0", "reserved"]          # one winner, loser saw 0 available
    assert stock_of(db, product.id) == (1, 1)                        # on_hand untouched, exactly 1 held
    assert db.execute(select(func.count()).select_from(Reservation).where(Reservation.product_id == product.id)).scalar_one() == 1


def test_last_unit_api_level_one_201_one_409_with_clear_error(app, auth, db):
    product = make_product(db, stock=1)
    headers = [auth("alpha-buyer"), auth("beta-buyer")]

    def attempt(i):
        with TestClient(app) as c:                                   # separate client + connection per buyer
            return c.post("/api/v1/inventory/reservations", json={"product_id": str(product.id), "quantity": 1}, headers=headers[i])

    responses = race(2, attempt)
    assert sorted(r.status_code for r in responses) == [201, 409]
    loser = next(r for r in responses if r.status_code == 409).json()["error"]
    assert loser["code"] == "INSUFFICIENT_STOCK" and loser["details"]["requested"] == 1 and loser["details"]["available"] == 0
    assert "Insufficient stock" in loser["message"]
    assert stock_of(db, product.id) == (1, 1)


@pytest.mark.parametrize("stock,buyers", [(5, 25), (1, 12), (10, 10)])
def test_never_oversells_under_heavy_contention(db, stock, buyers):
    product = make_product(db, stock=stock)
    lena = user_by_email(db, LENA)

    def attempt(_):
        with get_sessionmaker()() as s:
            try:
                inventory.reserve(s, product_id=product.id, quantity=1, company_id=lena.company_id, user_id=lena.id)
                s.commit()
                return True
            except InsufficientStock:
                s.rollback()
                return False

    wins = sum(race(buyers, attempt))
    assert wins == min(stock, buyers)
    on_hand, reserved = stock_of(db, product.id)
    assert reserved == wins <= on_hand == stock
    assert db.execute(select(func.count()).select_from(Reservation).where(Reservation.product_id == product.id, Reservation.status == "active")).scalar_one() == wins


def test_two_checkouts_for_the_last_unit_one_order_and_no_partial_reservation(app, auth, db):
    hero, other = make_product(db, stock=1), make_product(db, stock=50)
    h_alpha, h_beta = auth("alpha-buyer"), auth("beta-buyer")
    with TestClient(app) as c:
        for h in (h_alpha, h_beta):
            c.delete("/api/v1/cart", headers=h)
            assert c.put("/api/v1/cart/items", json={"product_id": str(other.id), "quantity": 2}, headers=h).status_code == 200
            assert c.put("/api/v1/cart/items", json={"product_id": str(hero.id), "quantity": 1}, headers=h).status_code == 200
    body = {"po_reference": "RACE", "shipping_address": SHIP}

    def attempt(i):
        with TestClient(app) as c:
            return c.post("/api/v1/cart/checkout", json=body, headers=[h_alpha, h_beta][i], )

    responses = race(2, attempt)
    assert sorted(r.status_code for r in responses) == [201, 409]
    assert next(r for r in responses if r.status_code == 409).json()["error"]["code"] == "INSUFFICIENT_STOCK"
    # all-or-nothing: only the winner consumed stock for BOTH lines; the loser's savepoint rolled back its reservation on `other`
    assert stock_of(db, hero.id) == (0, 0)
    assert stock_of(db, other.id) == (48, 0)
    assert db.execute(select(func.count()).select_from(Reservation).where(Reservation.product_id == other.id)).scalar_one() == 1
    assert db.execute(select(func.count()).select_from(Order).where(Order.po_reference == "RACE")).scalar_one() == 1
    # the loser's cart is intact so they can adjust and retry
    loser_headers = h_beta if responses[0].status_code == 201 else h_alpha
    with TestClient(app) as c:
        assert len(c.get("/api/v1/cart", headers=loser_headers).json()["lines"]) == 2
        for h in (h_alpha, h_beta):  # leave no cart state behind for other tests
            c.delete("/api/v1/cart", headers=h)


def test_overlapping_multi_line_orders_do_not_deadlock(db):
    a, b = make_product(db, stock=100), make_product(db, stock=100)
    lena = user_by_email(db, LENA)

    def attempt(i):
        items = [orders.LineInput(a.id, 1), orders.LineInput(b.id, 1)]
        if i % 2:
            items.reverse()                                          # opposite request order on purpose
        with get_sessionmaker()() as s:
            order, created = orders.place_order(s, actor=s.get(type(lena), lena.id), items=items, po_reference=None,
                                                shipping_address=SHIP, idempotency_key=f"dl-{uuid.uuid4()}")
            s.commit()
            return created

    assert all(race(16, attempt))
    assert stock_of(db, a.id) == (84, 0) and stock_of(db, b.id) == (84, 0)


def test_idempotent_checkout_under_concurrent_retries_creates_one_order(app, auth, db):
    product = make_product(db, stock=20)
    key = f"idem-{uuid.uuid4()}"
    h = auth("alpha-buyer")
    with TestClient(app) as c:
        c.delete("/api/v1/cart", headers=h)
        c.put("/api/v1/cart/items", json={"product_id": str(product.id), "quantity": 3}, headers=h)

    def attempt(_):
        with TestClient(app) as c:
            return c.post("/api/v1/cart/checkout", json={"shipping_address": SHIP}, headers={**h, "Idempotency-Key": key})

    responses = race(6, attempt)
    assert {r.status_code for r in responses} <= {200, 201} and sum(r.status_code == 201 for r in responses) == 1
    assert len({r.json()["id"] for r in responses}) == 1
    assert db.execute(select(func.count()).select_from(Order).where(Order.idempotency_key == key)).scalar_one() == 1
    assert stock_of(db, product.id) == (17, 0)                        # stock consumed exactly once


def test_release_is_idempotent_and_restores_availability(db):
    product = make_product(db, stock=2)
    lena = user_by_email(db, LENA)
    res = inventory.reserve(db, product_id=product.id, quantity=2, company_id=lena.company_id, user_id=lena.id)
    db.commit()
    with pytest.raises(InsufficientStock):
        inventory.reserve(db, product_id=product.id, quantity=1, company_id=lena.company_id, user_id=lena.id)
    db.rollback()
    inventory.release(db, res.id)
    inventory.release(db, res.id)                                    # second release is a no-op
    db.commit()
    assert stock_of(db, product.id) == (2, 0)
    inventory.reserve(db, product_id=product.id, quantity=2, company_id=lena.company_id, user_id=lena.id)
    db.commit()


def test_expired_holds_are_swept_back_into_stock(db):
    from datetime import timedelta

    from forge_api.core.types import utcnow
    product = make_product(db, stock=3)
    lena = user_by_email(db, LENA)
    inventory.reserve(db, product_id=product.id, quantity=3, company_id=lena.company_id, user_id=lena.id, ttl_minutes=1)
    db.commit()
    assert inventory.expire_stale(db, now=utcnow()) == 0
    assert inventory.expire_stale(db, now=utcnow() + timedelta(minutes=2)) == 1
    db.commit()
    assert stock_of(db, product.id) == (3, 0)


def test_database_constraint_is_a_backstop_against_negative_stock(db):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError
    product = make_product(db, stock=1)
    with pytest.raises(IntegrityError):
        db.execute(text("UPDATE inventory_items SET reserved = 5 WHERE product_id = :p"), {"p": product.id})
        db.commit()
    db.rollback()
