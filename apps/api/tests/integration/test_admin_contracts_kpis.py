from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select, text

from forge_api.modules.catalog.models import Product
from forge_api.modules.inventory.models import InventoryItem
from forge_api.modules.orders.models import Order
from tests.conftest import SHIP, make_product

API = "/api/v1"


def test_kpis_are_live_aggregates_not_constants(client, auth, db):
    ops, buyer = auth("platform-operator"), auth("beta-buyer")
    k0 = client.get(f"{API}/admin/kpis", headers=ops).json()
    # independent SQL truth
    assert k0["total_orders"] == db.execute(select(func.count()).select_from(Order)).scalar_one()
    assert Decimal(k0["procurement_value"]) == db.execute(select(func.coalesce(func.sum(Order.total), 0)).where(Order.status != "cancelled")).scalar_one()
    assert k0["low_stock_items"] == db.execute(text("select count(*) from inventory_items where on_hand - reserved <= reorder_level")).scalar_one()
    assert k0["pending_approvals"] == db.execute(text("select count(*) from quotes where status in ('submitted','under_review')")).scalar_one()
    assert sum(k0["orders_by_status"].values()) == k0["total_orders"]

    p = make_product(db, 10, price="250.00")
    client.delete(f"{API}/cart", headers=buyer)
    client.put(f"{API}/cart/items", json={"product_id": str(p.id), "quantity": 4}, headers=buyer)
    assert client.post(f"{API}/cart/checkout", json={"shipping_address": SHIP}, headers=buyer).status_code == 201
    k1 = client.get(f"{API}/admin/kpis", headers=ops).json()
    assert k1["total_orders"] == k0["total_orders"] + 1
    assert Decimal(k1["procurement_value"]) - Decimal(k0["procurement_value"]) == Decimal("1000.00")      # 4 x 250.00 exactly
    assert k1["erp_queue_depth"] >= k0["erp_queue_depth"] + 1
    assert k1["trend"] and sum(d["orders"] for d in k1["trend"]) >= 1


def test_low_stock_is_driven_by_available_not_on_hand(client, auth, db):
    ops = auth("platform-operator")
    p = make_product(db, 6)                                    # reorder_level=1 in make_product
    before = client.get(f"{API}/admin/kpis", headers=ops).json()["low_stock_items"]
    r = client.post(f"{API}/admin/inventory/{p.id}/adjust", json={"delta": -5, "reason": "Cycle count correction"}, headers=ops)
    assert r.status_code == 200 and r.json()["low_stock"] is True and r.json()["available"] == 1
    assert client.get(f"{API}/admin/kpis", headers=ops).json()["low_stock_items"] == before + 1
    low = client.get(f"{API}/admin/inventory", params={"low_stock": "true", "page_size": 100}, headers=ops).json()["items"]
    assert p.sku in {x["sku"] for x in low}
    assert client.post(f"{API}/admin/inventory/{p.id}/adjust", json={"delta": -50, "reason": "too much"}, headers=ops).status_code == 409


def test_operator_sees_all_tenants_with_company_names(client, auth):
    ops = auth("platform-operator")
    orders = client.get(f"{API}/admin/orders", params={"page_size": 100}, headers=ops).json()["items"]
    assert {o["company_name"] for o in orders} >= {"Alpha Automation GmbH", "Beta Industrial Supply S.A."}
    one = client.get(f"{API}/admin/orders/{orders[0]['id']}", headers=ops).json()
    assert one["company_name"] and one["lines"]
    cos = client.get(f"{API}/admin/companies", headers=ops).json()
    alpha = next(c for c in cos if c["slug"] == "alpha")
    assert alpha["users"] == 4 and alpha["orders"] > 0 and alpha["active_contracts"] == 1


def test_contract_management_changes_the_price_the_customer_sees(client, auth, db):
    ops = auth("platform-operator")
    cos = {c["slug"]: c for c in client.get(f"{API}/admin/companies", headers=ops).json()}
    p = make_product(db, 10, price="100.00", sku="CT-MGMT-1")
    from forge_api.core.security import create_access_token
    from forge_api.modules.identity.models import User
    gamma_user = db.execute(select(User).where(User.company_id == cos["gamma"]["id"])).scalars().first()
    gh = {"Authorization": f"Bearer {create_access_token(gamma_user.id)[0]}"}
    assert client.get(f"{API}/catalog/products/{p.id}", headers=gh).json()["your_price"] == "100.00"
    body = {"company_id": cos["gamma"]["id"], "name": "Gamma Special", "status": "active", "valid_from": "2020-01-01", "valid_to": None,
            "tiers": [{"sku": "CT-MGMT-1", "min_qty": 1, "unit_price": "80.00"}, {"sku": "CT-MGMT-1", "min_qty": 10, "unit_price": "70.00"}]}
    created = client.post(f"{API}/admin/contracts", json=body, headers=ops)
    assert created.status_code == 201 and created.json()["tier_count"] == 2
    seen = client.get(f"{API}/catalog/products/{p.id}", headers=gh).json()
    assert seen["your_price"] == "80.00" and seen["contract_name"] == "Gamma Special" and [t["unit_price"] for t in seen["price_tiers"]] == ["80.00", "70.00"]
    # expiring the contract withdraws the price immediately
    body["status"] = "expired"
    assert client.put(f"{API}/admin/contracts/{created.json()['id']}", json=body, headers=ops).status_code == 200
    assert client.get(f"{API}/catalog/products/{p.id}", headers=gh).json()["your_price"] == "100.00"
    # validation
    assert client.post(f"{API}/admin/contracts", json={**body, "tiers": [{"sku": "NOPE", "min_qty": 1, "unit_price": "1.00"}]}, headers=ops).status_code == 422
    dup = {**body, "tiers": [body["tiers"][0], body["tiers"][0]]}
    assert client.post(f"{API}/admin/contracts", json=dup, headers=ops).status_code == 422
    assert client.post(f"{API}/admin/contracts", json={**body, "valid_to": "2019-01-01"}, headers=ops).status_code == 422


def test_product_management_and_audit_log(client, auth, db):
    ops = auth("platform-operator")
    cat = client.get(f"{API}/catalog/categories", headers=ops).json()[-1]["id"]
    new = {"sku": "NEW-TEST-9", "name": "Brand new thing", "brand": "TestBrand", "category_id": cat, "base_price": "12.50", "initial_stock": 7}
    assert client.post(f"{API}/admin/products", json=new, headers=ops).status_code == 201
    assert client.post(f"{API}/admin/products", json=new, headers=ops).json()["error"]["code"] == "SKU_EXISTS"
    pid = db.execute(select(Product.id).where(Product.sku == "NEW-TEST-9")).scalar_one()
    assert client.patch(f"{API}/admin/products/{pid}", json={"is_active": False}, headers=ops).status_code == 200
    assert client.get(f"{API}/catalog/products/{pid}", headers=ops).status_code == 404                  # inactive products disappear from the catalogue
    log = client.get(f"{API}/admin/audit", params={"entity_type": "product", "page_size": 5}, headers=ops).json()
    assert {e["action"] for e in log["items"]} >= {"product.created", "product.updated"}
    assert db.get(InventoryItem, pid).on_hand == 7


def test_audit_log_is_filterable_and_never_contains_secrets(client, auth):
    ops = auth("platform-operator")
    page = client.get(f"{API}/admin/audit", params={"page_size": 100}, headers=ops).json()
    assert page["total"] > 30
    assert "password" not in str(page).lower() and "jwt" not in str(page).lower()
    orders_only = client.get(f"{API}/admin/audit", params={"action": "order.placed", "page_size": 100}, headers=ops).json()
    assert orders_only["items"] and {e["action"] for e in orders_only["items"]} == {"order.placed"}


def test_settings_endpoint_hides_secrets(client, auth):
    s = client.get(f"{API}/admin/settings", headers=auth("platform-operator")).json()
    text_ = str(s).lower()
    assert "secret" not in text_ and "token" not in text_.replace("jwt_ttl", "") and s["demo_mode"] is True
