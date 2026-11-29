"""HTTP client for the ERP. Classifies failures so the dispatcher knows what is safe to retry."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx


class ErpTransientError(Exception):
    """Timeout, connection failure, 5xx, 408/425/429: the request may be retried (idempotency key makes that safe)."""

    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


class ErpPermanentError(Exception):
    """4xx: retrying the same payload will never succeed; dead-letter for operator attention."""

    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


@dataclass
class ErpResult:
    status_code: int
    body: dict[str, Any]
    replay: bool
    duration_ms: int


class ErpClient:
    def __init__(self, base_url: str, *, timeout: float = 5.0, admin_token: str = "", transport: httpx.BaseTransport | None = None):
        self._base = base_url.rstrip("/")
        self._timeout = timeout
        self._admin_token = admin_token
        self._transport = transport

    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self._base, timeout=self._timeout, transport=self._transport)

    def post_purchase_order(self, payload: dict[str, Any], idempotency_key: str) -> ErpResult:
        start = time.perf_counter()
        try:
            with self._client() as c:
                r = c.post("/erp/v1/purchase-orders", json=payload, headers={"Idempotency-Key": idempotency_key})
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ErpTransientError(f"{type(exc).__name__}: {exc}") from exc
        ms = int((time.perf_counter() - start) * 1000)
        if r.status_code in (408, 425, 429) or r.status_code >= 500:
            raise ErpTransientError(f"ERP responded HTTP {r.status_code}", r.status_code)
        if r.status_code >= 400:
            raise ErpPermanentError(f"ERP rejected the purchase order (HTTP {r.status_code}): {r.text[:300]}", r.status_code)
        body = r.json() if r.content else {}
        return ErpResult(r.status_code, body, r.headers.get("Idempotent-Replay") == "true" or r.status_code == 200, ms)

    def inventory_changes(self, after: int) -> list[dict[str, Any]]:
        try:
            with self._client() as c:
                r = c.get("/erp/v1/inventory/changes", params={"after": after})
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ErpTransientError(str(exc)) from exc
        if r.status_code >= 400:
            raise ErpTransientError(f"ERP responded HTTP {r.status_code}", r.status_code)
        return list(r.json().get("changes", []))

    # ---- demo fault-injection control plane (platform operator only, proxied by the API) ----
    def _admin(self, method: str, path: str, **kw: Any) -> dict[str, Any]:
        try:
            with self._client() as c:
                r = c.request(method, path, headers={"X-Admin-Token": self._admin_token}, **kw)
        except httpx.HTTPError as exc:
            raise ErpTransientError(f"ERP simulator unreachable: {exc}") from exc
        if r.status_code >= 400:
            raise ErpPermanentError(f"ERP admin call failed (HTTP {r.status_code})", r.status_code)
        return r.json()

    def get_faults(self) -> dict[str, Any]:
        return self._admin("GET", "/erp/v1/admin/faults")

    def set_faults(self, config: dict[str, Any]) -> dict[str, Any]:
        return self._admin("PUT", "/erp/v1/admin/faults", json=config)

    def reset(self) -> dict[str, Any]:
        return self._admin("POST", "/erp/v1/admin/reset")

    def advance_order(self, erp_order_id: str, status: str) -> dict[str, Any]:
        return self._admin("POST", f"/erp/v1/admin/orders/{erp_order_id}/status", json={"status": status})

    def goods_receipt(self, sku: str, quantity: int) -> dict[str, Any]:
        return self._admin("POST", "/erp/v1/admin/goods-receipt", json={"sku": sku, "quantity": quantity})

    def snapshot(self) -> dict[str, Any]:
        with self._client() as c:
            return c.get("/erp/v1/inventory").json()
