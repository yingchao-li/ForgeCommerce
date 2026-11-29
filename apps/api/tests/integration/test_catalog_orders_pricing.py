from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select

from forge_api.modules.catalog.models import Product
from forge_api.modules.inventory.models import InventoryItem
from tests.conftest import SHIP, make_product

API = "/api/v1"


def test_catalog_search_filter_sort_and_pagination(client, auth):
    h = auth("alpha-buyer")
    r = client.get(f"{API}/catalog/products", params={"q": "servo", "page_size": 50}, headers=h).json()
    assert r["total"] >= 6 and all("servo" in (p["name"] + p["description"] + p["category"]["name"]).lower() for p in r["items"])
    cat = client.get(f"{API}/catalog/products", params={"category": "frequency-converters", "page_size": 50}, headers=h).json()
    assert cat["total"] == 8 and {p["category"]["slug"] for p in cat["items"]} == {"frequency-converters"}
    parent = client.get(f"{API}/catalog/products", params={"category": "drives-motion", "page_size": 100}, headers=h).json()
    assert parent["total"] == 18                                                       # parent category includes its sub-categories
    asc = client.get(f"{API}/catalog/products", params={"sort": "price_asc", "page_size": 100}, headers=h).json()["items"]
    prices = [Decimal(p["list_price"]) for p in asc]
    assert prices == sorted(prices)
    p1 = client.get(f"{API}/catalog/products", params={"page": 1, "page_size": 10}, headers=h).json()
    p2 = client.get(f"{API}/catalog/products", params={"page": 2, "page_size": 10}, headers=h).json()
    assert len(p1["items"]) == 10 and not {x["id"] for x in p1["items"]} & {x["id"] for x in p2["items"]} and p1["total"] == p2["total"] >= 80
    cheap = client.get(f"{API}/catalog/products", params={"max_price": "10", "page_size": 100}, headers=h).json()
    assert cheap["items"] and all(Decimal(p["list_price"]) <= 10 for p in cheap["items"])
    assert client.get(f"{API}/catalog/products", params={"sort": "bogus"}, headers=h).status_code == 422
    assert client.get(f"{API}/catalog/products", params={"q": "100%_"}, headers=h).json()["total"] == 0   # LIKE wildcards are escaped


def test_stock_filter_and_availability_status(client, auth, db):
    h = auth("alpha-buyer")
    in_stock = client.get(f"{API}/catalog/products", params={"in_stock": "true", "page_size": 100}, headers=h).json()["items"]
    assert all(p["availability"]["available"] > 0 for p in in_stock)
    by_sku = {p["sku"]: p for p in client.get(f"{API}/catalog/products", params={"page_size": 100}, headers=h).json()["items"]}
    assert by_sku["TN-SW-24P"]["availability"]["status"] == "out_of_stock"
    assert by_sku["FC-DEMO-LAST-UNIT"]["availability"] == {"status": "low_stock", "available": 1, "lead_time_days": 1}


def test_product_comparison(client, auth):
    h = auth("alpha-buyer")
    ps = client.get(f"{API}/catalog/products", params={"category": "servo-motors", "page_size": 3}, headers=h).json()["items"]
    r = client.get(f"{API}/catalog/compare", params={"ids": ",".join(p["id"] for p in ps)}, headers=h)
    assert r.status_code == 200 and len(r.json()) == 3 and "Rated torque" in r.json()[0]["specs"]
    assert client.get(f"{API}/catalog/compare", params={"ids": ps[0]["id"]}, headers=h).status_code == 422
    assert client.get(f"{API}/catalog/compare", params={"ids": "nope,nope"}, headers=h).status_code == 422


def test_price_ladder_shown_to_the_buyer_matches_what_checkout_charges(client, auth, db):
    h = auth("alpha-buyer")
    hero = db.execute(select(Product).where(Product.sku == "KD-FC-0750")).scalar_one()
    detail = client.get(f"{API}/catalog/products/{hero.id}", headers=h).json()
    ladder = {t["min_qty"]: Decimal(t["unit_price"]) for t in detail["price_tiers"]}
    client.delete(f"{API}/cart", headers=h)
    for qty in (1, 10, 11):
        client.put(f"{API}/cart/items", json={"product_id": str(hero.id), "quantity": qty}, headers=h)
        line = client.get(f"{API}/cart", headers=h).json()["lines"][0]
        expected = ladder[max(m for m in ladder if m <= qty)]
        assert Decimal(line["unit_price"]) == expected and Decimal(line["line_total"]) == expected * qty
    client.delete(f"{API}/cart", headers=h)


def test_order_totals_are_exact_decimals_priced_by_the_server(client, auth, db):
    h = auth("beta-buyer")
    a, b = make_product(db, 100, price="19.99"), make_product(db, 100, price="0.10")
    client.delete(f"{API}/cart", headers=h)
    client.put(f"{API}/cart/items", json={"product_id": str(a.id), "quantity": 3}, headers=h)
    client.put(f"{API}/cart/items", json={"product_id": str(b.id), "quantity": 3}, headers=h)
    r = client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers=h)
    o = r.json()
    assert o["total"] == "60.27" and {l["line_total"] for l in o["lines"]} == {"59.97", "0.30"}
    assert Decimal(o["total"]) == sum(Decimal(l["line_total"]) for l in o["lines"])
    # the API has no way to supply a price: unknown fields are ignored and prices come from the database
    client.put(f"{API}/cart/items", json={"product_id": str(a.id), "quantity": 1, "unit_price": "0.01"}, headers=h)
    assert client.get(f"{API}/cart", headers=h).json()["lines"][0]["unit_price"] == "19.99"
    client.delete(f"{API}/cart", headers=h)


def test_checkout_validation_and_insufficient_stock_leaves_the_cart_usable(client, auth, db):
    h = auth("alpha-buyer")
    client.delete(f"{API}/cart", headers=h)
    assert client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers=h).status_code == 422       # empty cart
    assert client.post(f"{API}/cart/checkout", json={"shipping_address": {"company": ""}}, headers=h).status_code == 422
    p = make_product(db, 2)
    assert client.put(f"{API}/cart/items", json={"product_id": str(p.id), "quantity": 0}, headers=h).status_code == 422
    assert client.put(f"{API}/cart/items", json={"product_id": str(uuid.uuid4()), "quantity": 1}, headers=h).status_code == 404
    client.put(f"{API}/cart/items", json={"product_id": str(p.id), "quantity": 5}, headers=h)
    r = client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers=h)
    assert r.status_code == 409 and r.json()["error"]["details"]["available"] == 2 and r.json()["error"]["details"]["requested"] == 5
    client.put(f"{API}/cart/items", json={"product_id": str(p.id), "quantity": 2}, headers=h)
    assert client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers=h).status_code == 201


def test_sequential_idempotent_checkout_replays_the_original_order(client, auth, db):
    h = auth("alpha-buyer")
    p = make_product(db, 10)
    key = str(uuid.uuid4())
    client.delete(f"{API}/cart", headers=h)
    client.put(f"{API}/cart/items", json={"product_id": str(p.id), "quantity": 2}, headers=h)
    first = client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers={**h, "Idempotency-Key": key})
    client.put(f"{API}/cart/items", json={"product_id": str(p.id), "quantity": 5}, headers=h)          # cart changed since
    again = client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers={**h, "Idempotency-Key": key})
    assert (first.status_code, again.status_code) == (201, 200) and first.json()["id"] == again.json()["id"]
    assert again.json()["lines"][0]["quantity"] == 2                                                   # the ORIGINAL order, not the new cart
    db.expire_all()
    assert db.get(InventoryItem, p.id).on_hand == 8
    client.delete(f"{API}/cart", headers=h)


def test_order_history_filters_and_details(client, auth):
    h = auth("alpha-buyer")
    page = client.get(f"{API}/orders", params={"page_size": 5}, headers=h).json()
    assert page["total"] >= 8 and len(page["items"]) == 5
    delivered = client.get(f"{API}/orders", params={"status": "delivered", "page_size": 100}, headers=h).json()["items"]
    assert delivered and all(o["status"] == "delivered" for o in delivered)
    num = page["items"][0]["number"]
    assert [o["number"] for o in client.get(f"{API}/orders", params={"q": num}, headers=h).json()["items"]] == [num]
    d = client.get(f"{API}/orders/{page['items'][0]['id']}", headers=h).json()
    assert d["lines"] and d["events"][0]["event_type"] == "order.confirmed" and d["shipping_address"]["country"] == "DE"
