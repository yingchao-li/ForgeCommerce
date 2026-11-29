from __future__ import annotations

import os
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

import forge_api.db_models  # noqa: F401
from forge_api.core.db import Base

API = "/api/v1"


def test_error_envelope_is_consistent_across_failure_types(client, auth):
    cases = [
        (client.get(f"{API}/orders"), 401, "UNAUTHORIZED"),
        (client.get(f"{API}/admin/kpis", headers=auth("alpha-buyer")), 403, "ROLE_FORBIDDEN"),
        (client.get(f"{API}/orders/00000000-0000-0000-0000-000000000000", headers=auth("alpha-buyer")), 404, "NOT_FOUND"),
        (client.post(f"{API}/cart/checkout", json={}, headers=auth("alpha-buyer")), 422, "VALIDATION_ERROR"),
        (client.get(f"{API}/does-not-exist"), 404, "HTTP_404"),
        (client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "x"}), 401, "UNAUTHORIZED"),
    ]
    for resp, status, code in cases:
        body = resp.json()
        assert resp.status_code == status and body["error"]["code"] == code, (resp.url, resp.text)
        assert set(body["error"]) == {"code", "message", "details", "request_id"} and resp.headers["x-request-id"]


def test_login_does_not_reveal_which_part_was_wrong(client):
    a = client.post(f"{API}/auth/login", json={"email": "lena.hoffmann@alpha-automation.example", "password": "wrong-password"})
    b = client.post(f"{API}/auth/login", json={"email": "ghost@example.com", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401 and a.json()["error"]["message"] == b.json()["error"]["message"]


def test_demo_login_only_works_for_seeded_personas(client):
    assert client.post(f"{API}/auth/demo-login", json={"persona": "nobody"}).status_code == 404
    personas = client.get(f"{API}/auth/personas").json()
    assert {p["key"] for p in personas} == {"alpha-buyer", "alpha-approver", "alpha-admin", "beta-buyer", "platform-operator"}
    assert all("password" not in p for p in personas)


def test_demo_mode_can_be_switched_off(app, monkeypatch):
    from fastapi.testclient import TestClient

    from forge_api.core.config import get_settings
    monkeypatch.setattr(get_settings(), "demo_mode", False)
    with TestClient(app) as c:
        assert c.post(f"{API}/auth/demo-login", json={"persona": "alpha-buyer"}).status_code == 403
        assert c.get(f"{API}/auth/personas").status_code == 403


def test_openapi_documents_the_core_workflows(client):
    spec = client.get("/openapi.json").json()
    for path in ("/api/v1/cart/checkout", "/api/v1/quotes/{quote_id}/approve", "/api/v1/inventory/reservations",
                 "/api/v1/integration/erp/events", "/api/v1/admin/integration/outbox", "/api/v1/catalog/products"):
        assert path in spec["paths"], path
    assert len(spec["paths"]) >= 55


def test_health_endpoints(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ready", "database": "up"}


def test_models_and_migrations_have_not_drifted():
    """The Alembic migrations are the source of truth: autogenerate must find NOTHING left to do."""
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"compare_type": True}), Base.metadata)
    assert diff == [], diff


def test_no_secrets_in_source_tree():
    root = Path(__file__).resolve().parents[2]
    needles = ("BEGIN PRIVATE KEY", "AKIA", "sk-ant-", "ghp_")
    for p in list((root / "forge_api").rglob("*.py")) + [root / "pyproject.toml"]:
        txt = p.read_text()
        assert not any(n in txt for n in needles), p
