"""Scenario C: Company A and Company B have different negotiated prices for the same product. A user of A tries every
way we can think of to read or change B's pricing, quotes and orders. The backend must refuse and leak nothing."""
from __future__ import annotations

import uuid
from decimal import Decimal

import jwt
import pytest
from sqlalchemy import select

from forge_api.core.config import get_settings
from forge_api.modules.catalog.models import Product
from forge_api.modules.identity.models import Company, User
from forge_api.modules.orders.models import Order
from forge_api.modules.pricing.models import PriceContract
from forge_api.modules.quotes.models import Quote
from tests.conftest import SHIP


@pytest.fixture
def ids(db):
    alpha = db.execute(select(Company).where(Company.slug == "alpha")).scalar_one()
    beta = db.execute(select(Company).where(Company.slug == "beta")).scalar_one()
    return {
        "alpha": alpha.id, "beta": beta.id,
        "beta_contract": db.execute(select(PriceContract).where(PriceContract.company_id == beta.id)).scalars().first(),
        "beta_quote": db.execute(select(Quote).where(Quote.company_id == beta.id)).scalars().first(),
        "beta_order": db.execute(select(Order).where(Order.company_id == beta.id)).scalars().first(),
        "alpha_quote": db.execute(select(Quote).where(Quote.company_id == alpha.id, Quote.status == "draft")).scalars().first(),
        "hero": db.execute(select(Product).where(Product.sku == "KD-FC-0750")).scalar_one(),
    }


def test_same_product_different_negotiated_price_per_tenant(client, auth, ids):
    hero = ids["hero"]
    a = client.get(f"/api/v1/catalog/products/{hero.id}", headers=auth("alpha-buyer")).json()
    b = client.get(f"/api/v1/catalog/products/{hero.id}", headers=auth("beta-buyer")).json()
    list_price = Decimal(hero.base_price)
    assert Decimal(a["list_price"]) == Decimal(b["list_price"]) == list_price
    assert Decimal(a["your_price"]) == (list_price * Decimal("0.86")).quantize(Decimal("0.01"))   # Alpha: 14 % off
    assert Decimal(b["your_price"]) == (list_price * Decimal("0.93")).quantize(Decimal("0.01"))   # Beta: 7 % off
    assert a["price_source"] == b["price_source"] == "contract" and a["contract_name"] != b["contract_name"]


def test_cannot_read_another_tenants_contracts_by_company_id(client, auth, ids):
    r = client.get(f"/api/v1/companies/{ids['beta']}/contracts", headers=auth("alpha-buyer"))
    assert r.status_code == 403 and r.json()["error"]["code"] == "CROSS_TENANT_FORBIDDEN"
    body = r.text
    assert ids["beta_contract"].name not in body and "Beta" not in body and str(ids["beta_contract"].id) not in body
    assert client.get(f"/api/v1/companies/{ids['beta']}/users", headers=auth("alpha-buyer")).status_code == 403


def test_cannot_read_another_tenants_contract_by_id_and_cannot_tell_it_exists(client, auth, ids):
    other = client.get(f"/api/v1/contracts/{ids['beta_contract'].id}", headers=auth("alpha-buyer"))
    missing = client.get(f"/api/v1/contracts/{uuid.uuid4()}", headers=auth("alpha-buyer"))
    assert other.status_code == missing.status_code == 404
    assert other.json()["error"]["code"] == missing.json()["error"]["code"] and other.json()["error"]["message"] == missing.json()["error"]["message"]


def test_cannot_read_or_act_on_another_tenants_quote(client, auth, db, ids):
    q = ids["beta_quote"]
    before = (q.status, q.total)
    for persona in ("alpha-buyer", "alpha-approver", "alpha-admin"):
        h = auth(persona)
        assert client.get(f"/api/v1/quotes/{q.id}", headers=h).status_code == 404
        for action in ("submit", "start-review", "approve"):
            assert client.post(f"/api/v1/quotes/{q.id}/{action}", headers=h).status_code == 404
        assert client.post(f"/api/v1/quotes/{q.id}/reject", json={"reason": "no way"}, headers=h).status_code == 404
        assert client.post(f"/api/v1/quotes/{q.id}/convert", json={"shipping_address": SHIP}, headers=h).status_code == 404
        assert client.put(f"/api/v1/quotes/{q.id}", json={"title": "hijack"}, headers=h).status_code == 404
    db.expire_all()
    assert (db.get(Quote, q.id).status, db.get(Quote, q.id).total) == before


def test_cannot_read_or_cancel_another_tenants_order(client, auth, ids):
    o = ids["beta_order"]
    h = auth("alpha-admin")
    assert client.get(f"/api/v1/orders/{o.id}", headers=h).status_code == 404
    assert client.post(f"/api/v1/orders/{o.id}/cancel", headers=h).status_code == 404


def test_list_endpoints_only_ever_return_the_callers_tenant(client, auth, ids):
    h = auth("alpha-approver")
    orders = client.get("/api/v1/orders", params={"page_size": 100}, headers=h).json()["items"]
    quotes = client.get("/api/v1/quotes", params={"page_size": 100}, headers=h).json()["items"]
    assert orders and quotes
    assert {o["company_id"] for o in orders} == {str(ids["alpha"])} and {q["company_id"] for q in quotes} == {str(ids["alpha"])}
    users = client.get(f"/api/v1/companies/{ids['alpha']}/users", headers=h).json()
    assert users and {u["company_id"] for u in users} == {str(ids["alpha"])}


def test_user_supplied_tenant_hints_are_ignored(client, auth, ids):
    hero = ids["hero"]
    h = auth("alpha-buyer")
    plain = client.get(f"/api/v1/catalog/products/{hero.id}", headers=h).json()["your_price"]
    tampered = client.get(f"/api/v1/catalog/products/{hero.id}", params={"company_id": str(ids["beta"])},
                          headers={**h, "X-Company-Id": str(ids["beta"]), "X-Tenant": "beta"}).json()["your_price"]
    assert plain == tampered
    # and the cart / quote creation derive pricing from the authenticated user, not from the body
    r = client.post("/api/v1/quotes", json={"company_id": str(ids["beta"]), "lines": [{"product_id": str(hero.id), "quantity": 1}]}, headers=h)
    assert r.status_code == 201 and r.json()["company_id"] == str(ids["alpha"])
    assert Decimal(r.json()["lines"][0]["unit_price"]) == Decimal(plain)


def test_forged_and_tampered_tokens_are_rejected(client, auth, db, ids):
    beta_user = db.execute(select(User).where(User.company_id == ids["beta"])).scalars().first()
    s = get_settings().jwt_secret
    bad = [
        jwt.encode({"sub": str(beta_user.id), "exp": 9999999999}, "attacker-secret-attacker-secret-attacker-1", algorithm="HS256"),
        jwt.encode({"sub": str(beta_user.id), "exp": 9999999999}, key=None, algorithm="none"),
    ]
    for t in bad:
        r = client.get("/api/v1/orders", headers={"Authorization": f"Bearer {t}"})
        assert r.status_code == 401
    # a correctly signed token for an ALPHA user that claims to be in/admin of BETA gets no extra reach: claims are ignored
    alpha_user = db.execute(select(User).where(User.email == "lena.hoffmann@alpha-automation.example")).scalar_one()
    sneaky = jwt.encode({"sub": str(alpha_user.id), "exp": 9999999999, "company_id": str(ids["beta"]), "role": "platform_admin"}, s, algorithm="HS256")
    h = {"Authorization": f"Bearer {sneaky}"}
    assert all(o["company_id"] == str(ids["alpha"]) for o in client.get("/api/v1/orders", headers=h).json()["items"])
    assert client.get("/api/v1/admin/kpis", headers=h).status_code == 403
    assert client.get("/api/v1/orders").status_code == 401                                      # no token


def test_roles_are_enforced_by_the_backend(client, auth, ids):
    buyer, approver, admin, ops = auth("alpha-buyer"), auth("alpha-approver"), auth("alpha-admin"), auth("platform-operator")
    hero = ids["hero"]
    # a buyer cannot review; an approver cannot review their own quote
    q = client.post("/api/v1/quotes", json={"lines": [{"product_id": str(hero.id), "quantity": 2}]}, headers=buyer).json()
    client.post(f"/api/v1/quotes/{q['id']}/submit", headers=buyer)
    r = client.post(f"/api/v1/quotes/{q['id']}/start-review", headers=buyer)
    assert r.status_code == 403 and r.json()["error"]["code"] == "REVIEWER_ROLE_REQUIRED"   # a buyer has no review rights at all
    other_buyer = auth("beta-buyer")
    assert client.post(f"/api/v1/quotes/{q['id']}/start-review", headers=other_buyer).status_code == 404
    own = client.post("/api/v1/quotes", json={"lines": [{"product_id": str(hero.id), "quantity": 1}]}, headers=approver).json()
    client.post(f"/api/v1/quotes/{own['id']}/submit", headers=approver)
    r = client.post(f"/api/v1/quotes/{own['id']}/start-review", headers=approver)
    assert r.status_code == 403 and r.json()["error"]["code"] == "SELF_APPROVAL_FORBIDDEN"
    # only company admins manage users; buyers cannot
    users = client.get(f"/api/v1/companies/{ids['alpha']}/users", headers=buyer).json()
    victim = next(u for u in users if u["email"].startswith("tobias"))
    assert client.patch(f"/api/v1/company/users/{victim['id']}", json={"role": "approver"}, headers=buyer).status_code == 403
    assert client.patch(f"/api/v1/company/users/{victim['id']}", json={"role": "platform_admin"}, headers=admin).status_code == 409
    # tenant users cannot reach the admin console; the operator cannot act as a customer
    for path in ("/admin/kpis", "/admin/orders", "/admin/audit", "/admin/integration/outbox", "/admin/contracts"):
        assert client.get(f"/api/v1{path}", headers=buyer).status_code == 403, path
        assert client.get(f"/api/v1{path}", headers=admin).status_code == 403, path
    assert client.get("/api/v1/cart", headers=ops).status_code == 403
    assert client.put("/api/v1/admin/integration/erp/faults", json={"mode": "none"}, headers=buyer).status_code == 403
    assert client.post("/api/v1/admin/demo/reset", headers=admin).status_code == 403


def test_company_admin_cannot_modify_users_of_another_company(client, auth, db, ids):
    beta_user = db.execute(select(User).where(User.company_id == ids["beta"])).scalars().first()
    r = client.patch(f"/api/v1/company/users/{beta_user.id}", json={"is_active": False}, headers=auth("alpha-admin"))
    assert r.status_code == 404
    db.expire_all()
    assert db.get(User, beta_user.id).is_active is True


def test_deactivated_users_lose_access_immediately(client, auth, db, ids):
    h = auth("alpha-buyer")
    tobias = db.execute(select(User).where(User.email == "tobias.richter@alpha-automation.example")).scalar_one()
    from forge_api.core.security import create_access_token
    token, _ = create_access_token(tobias.id)
    th = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=th).status_code == 200
    assert client.patch(f"/api/v1/company/users/{tobias.id}", json={"is_active": False}, headers=auth("alpha-admin")).status_code == 200
    assert client.get("/api/v1/auth/me", headers=th).status_code == 401           # same, still-valid token: refused at once
    assert client.patch(f"/api/v1/company/users/{tobias.id}", json={"is_active": True}, headers=auth("alpha-admin")).status_code == 200
    assert client.get("/api/v1/auth/me", headers=th).status_code == 200
    assert h


def test_carts_are_private_to_each_user(client, auth, ids):
    hero = ids["hero"]
    for persona in ("alpha-buyer", "alpha-approver", "beta-buyer"):
        client.delete("/api/v1/cart", headers=auth(persona))
    client.put("/api/v1/cart/items", json={"product_id": str(hero.id), "quantity": 3}, headers=auth("alpha-buyer"))
    assert client.get("/api/v1/cart", headers=auth("alpha-approver")).json()["lines"] == []
    assert client.get("/api/v1/cart", headers=auth("beta-buyer")).json()["lines"] == []
    client.delete("/api/v1/cart", headers=auth("alpha-buyer"))
