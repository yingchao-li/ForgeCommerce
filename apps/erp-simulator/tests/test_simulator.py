"""Unit/contract tests for the ERP simulator itself (separate process in production)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from erp_sim.main import create_app

PO = {"order_number": "FC-1001", "lines": [{"sku": "KD-FC-0750", "quantity": 2}]}
H = {"Idempotency-Key": "forge:FC-1001"}
ADMIN = {"X-Admin-Token": "t0ken-for-tests"}


@pytest.fixture()
def erp(tmp_path, monkeypatch):
    monkeypatch.setenv("ERP_ADMIN_TOKEN", ADMIN["X-Admin-Token"])
    monkeypatch.delenv("FORGE_CALLBACK_URL", raising=False)
    return TestClient(create_app(str(tmp_path / "erp.db")))


def test_health(erp):
    assert erp.get("/health").json() == {"status": "ok"}


def test_purchase_order_requires_idempotency_key_and_payload(erp):
    assert erp.post("/erp/v1/purchase-orders", json=PO).status_code == 400
    assert erp.post("/erp/v1/purchase-orders", json={"order_number": "X"}, headers=H).status_code == 422


def test_replay_with_same_key_returns_original_without_creating_a_second_po(erp):
    first = erp.post("/erp/v1/purchase-orders", json=PO, headers=H)
    again = erp.post("/erp/v1/purchase-orders", json=PO, headers=H)
    assert (first.status_code, again.status_code) == (201, 200)
    assert again.headers["Idempotent-Replay"] == "true"
    assert first.json()["erp_order_id"] == again.json()["erp_order_id"]
    stats = erp.get("/erp/v1/admin/stats", headers=ADMIN).json()
    assert stats["purchase_orders_stored"] == 1 and stats["duplicates_prevented"] == 1


def test_same_order_number_under_a_different_key_conflicts(erp):
    erp.post("/erp/v1/purchase-orders", json=PO, headers=H)
    assert erp.post("/erp/v1/purchase-orders", json=PO, headers={"Idempotency-Key": "other"}).status_code == 409


def test_admin_endpoints_need_the_token(erp):
    assert erp.get("/erp/v1/admin/faults").status_code in (401, 403)
    assert erp.get("/erp/v1/admin/faults", headers={"X-Admin-Token": "wrong"}).status_code in (401, 403)
    assert erp.get("/erp/v1/admin/faults", headers=ADMIN).status_code == 200


def test_http_500_fault_is_injected_then_cleared(erp):
    assert erp.put("/erp/v1/admin/faults", json={"mode": "http_500"}, headers=ADMIN).json()["mode"] == "http_500"
    assert erp.post("/erp/v1/purchase-orders", json=PO, headers=H).status_code >= 500
    erp.put("/erp/v1/admin/faults", json={"mode": "none"}, headers=ADMIN)
    assert erp.post("/erp/v1/purchase-orders", json=PO, headers=H).status_code == 201


def test_fault_with_remaining_calls_expires_by_itself(erp):
    erp.put("/erp/v1/admin/faults", json={"mode": "http_500", "remaining": 1}, headers=ADMIN)
    assert erp.post("/erp/v1/purchase-orders", json=PO, headers=H).status_code >= 500
    assert erp.post("/erp/v1/purchase-orders", json=PO, headers=H).status_code == 201


def test_reset_wipes_state_and_faults(erp):
    erp.post("/erp/v1/purchase-orders", json=PO, headers=H)
    erp.put("/erp/v1/admin/faults", json={"mode": "http_500"}, headers=ADMIN)
    assert erp.post("/erp/v1/admin/reset", headers=ADMIN).json() == {"status": "reset"}
    assert erp.get("/erp/v1/admin/stats", headers=ADMIN).json()["purchase_orders_stored"] == 0
    assert erp.get("/erp/v1/admin/faults", headers=ADMIN).json()["mode"] == "none"
