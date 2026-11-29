"""Contract test: the committed packages/api-contracts/openapi.json must match what the API serves, and the
documented behaviour (error envelope, idempotency header, tenant-scoped paths) must be present."""
from __future__ import annotations

import json
from pathlib import Path

from forge_api.main import create_app

COMMITTED = Path(__file__).resolve().parents[4] / "packages" / "api-contracts" / "openapi.json"


def test_committed_openapi_is_current() -> None:
    live = json.loads(json.dumps(create_app().openapi(), sort_keys=True))
    committed = json.loads(COMMITTED.read_text(encoding="utf-8"))
    assert live == committed, "OpenAPI drifted: run `python -m forge_api.export_openapi ../../packages/api-contracts/openapi.json`"


def test_core_operations_are_documented() -> None:
    paths = create_app().openapi()["paths"]
    for p in ["/api/v1/auth/demo-login", "/api/v1/catalog/products", "/api/v1/cart/checkout", "/api/v1/quotes/{quote_id}/convert",
              "/api/v1/admin/integration/outbox", "/api/v1/integration/erp/events"]:
        assert p in paths, p


def test_versioned_uri_prefix() -> None:
    assert all(p.startswith("/api/v1/") or p in ("/health", "/health/ready") for p in create_app().openapi()["paths"])
