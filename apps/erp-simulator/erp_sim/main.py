"""Simulated ERP. Realistic REST surface + deliberate misbehaviour.

Endpoints (all under /erp/v1):
  POST /purchase-orders            idempotent on the Idempotency-Key header (replay => 200 + Idempotent-Replay: true)
  GET  /purchase-orders[/{id}]     what the ERP actually holds
  GET  /inventory/changes?after=N  goods-receipt / adjustment feed (cursor based)
  GET  /inventory                  snapshot of ERP stock movements per SKU
  POST /admin/goods-receipt        simulate a warehouse receipt           (X-Admin-Token)
  POST /admin/orders/{id}/status   progress an order; pushes a signed callback to the shop  (X-Admin-Token)
  GET|PUT /admin/faults            fault injection control               (X-Admin-Token)
  GET  /admin/stats                requests received vs POs stored vs duplicates prevented
  POST /admin/reset                wipe state
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import random
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse

log = logging.getLogger("erp")
logging.basicConfig(level=logging.INFO, format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')

FAULT_MODES = {"none", "http_500", "unavailable", "timeout", "timeout_after_commit", "delay", "duplicate_events", "flaky"}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Faults:
    """Process-wide fault configuration. `remaining` = number of faulted requests left (None => until cleared)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.mode, self.delay_ms, self.remaining, self.probability = "none", 0, None, 1.0
        self.injected = 0

    def configure(self, cfg: dict[str, Any]) -> None:
        mode = cfg.get("mode", "none")
        if mode not in FAULT_MODES:
            raise HTTPException(422, f"mode must be one of {sorted(FAULT_MODES)}")
        with self.lock:
            self.mode = mode
            self.delay_ms = int(cfg.get("delay_ms", 0))
            rem = cfg.get("remaining")
            self.remaining = int(rem) if rem is not None else None
            self.probability = float(cfg.get("probability", 1.0))

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {"mode": self.mode, "delay_ms": self.delay_ms, "remaining": self.remaining,
                    "probability": self.probability, "injected_total": self.injected}

    def take(self) -> str:
        """Return the fault to apply to THIS request ('none' when healthy), consuming budget."""
        with self.lock:
            if self.mode == "none":
                return "none"
            if self.mode == "flaky" and random.random() > self.probability:
                return "none"
            if self.mode != "flaky" and self.probability < 1.0 and random.random() > self.probability:
                return "none"
            mode = self.mode
            if self.remaining is not None:
                self.remaining -= 1
                if self.remaining <= 0:
                    self.mode, self.remaining = "none", None
            self.injected += 1
            return "http_500" if mode == "flaky" else mode


class Store:
    def __init__(self, path: str) -> None:
        self.path = path
        self._local = threading.local()
        self.init()

    @contextmanager
    def conn(self):  # type: ignore[no-untyped-def]
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        try:
            yield c
        finally:
            c.close()

    def init(self) -> None:
        with self.conn() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS purchase_orders(
              erp_order_id TEXT PRIMARY KEY, order_number TEXT UNIQUE NOT NULL, idempotency_key TEXT UNIQUE NOT NULL,
              status TEXT NOT NULL, payload TEXT NOT NULL, received_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS inventory_changes(
              change_id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT NOT NULL, delta INTEGER NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS counters(name TEXT PRIMARY KEY, value INTEGER NOT NULL);
            """)

    def bump(self, name: str) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO counters(name,value) VALUES(?,1) ON CONFLICT(name) DO UPDATE SET value=value+1", (name,))

    def reset(self) -> None:
        with self.conn() as c:
            c.executescript("DELETE FROM purchase_orders; DELETE FROM inventory_changes; DELETE FROM counters; DELETE FROM sqlite_sequence;")


def create_app(db_path: str | None = None) -> FastAPI:
    store = Store(db_path or os.environ.get("ERP_DB_PATH", "erp.db"))
    faults = Faults()
    admin_token = os.environ.get("ERP_ADMIN_TOKEN", "")
    callback_url = os.environ.get("FORGE_CALLBACK_URL", "")
    callback_secret = os.environ.get("ERP_CALLBACK_SECRET", "")
    app = FastAPI(title="ForgeCommerce ERP Simulator", version="1.0.0",
                  description="Fictional ERP used to demonstrate retry, idempotency and outbox-based integration.")
    app.state.store, app.state.faults = store, faults

    def require_admin(token: str | None) -> None:
        if not admin_token or not token or not hmac.compare_digest(token, admin_token):
            raise HTTPException(403, "admin token required")

    def apply_fault(fault: str) -> None:
        """Faults that act BEFORE any state change."""
        if fault == "http_500":
            raise HTTPException(500, "simulated internal ERP error")
        if fault == "unavailable":
            raise HTTPException(503, "ERP temporarily unavailable", headers={"Retry-After": "5"})
        if fault == "timeout":
            time.sleep((faults.delay_ms or 15000) / 1000)  # longer than any sane client timeout; nothing is committed
            raise HTTPException(504, "gateway timeout")

    def send_callback(event_type: str, data: dict[str, Any], duplicate: bool) -> None:
        if not callback_url:
            return
        event = {"event_id": f"evt-{data['erp_order_id']}-{event_type}", "type": event_type, "occurred_at": now_iso(), "data": data}
        body = json.dumps(event).encode()
        sig = "sha256=" + hmac.new(callback_secret.encode(), body, hashlib.sha256).hexdigest()
        for n in range(2 if duplicate else 1):
            for attempt in range(1, 5):
                try:
                    r = httpx.post(callback_url, content=body, timeout=5, headers={"X-Forge-Signature": sig, "Content-Type": "application/json"})
                    log.info("callback %s -> %s (copy %d)", event_type, r.status_code, n + 1)
                    if r.status_code < 500:
                        break
                except httpx.HTTPError as exc:
                    log.warning("callback failed (%s), attempt %d", exc, attempt)
                time.sleep(0.5 * attempt)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/erp/v1/purchase-orders")
    def receive_po(payload: dict[str, Any], response: Response, background: BackgroundTasks,
                   idempotency_key: str | None = Header(default=None)) -> Any:
        store.bump("po_requests")
        fault = faults.take()
        apply_fault(fault)
        if fault == "delay":
            time.sleep(faults.delay_ms / 1000)
        if not idempotency_key:
            raise HTTPException(400, "Idempotency-Key header is required")
        number = payload.get("order_number")
        if not number or not payload.get("lines"):
            raise HTTPException(422, "order_number and lines are required")

        erp_id = f"ERP-{uuid.uuid4().hex[:10].upper()}"
        created = True
        with store.conn() as c:
            try:
                c.execute("INSERT INTO purchase_orders(erp_order_id,order_number,idempotency_key,status,payload,received_at) VALUES(?,?,?,?,?,?)",
                          (erp_id, number, idempotency_key, "received", json.dumps(payload), now_iso()))
            except sqlite3.IntegrityError:
                created = False
                row = c.execute("SELECT * FROM purchase_orders WHERE idempotency_key=? OR order_number=?", (idempotency_key, number)).fetchone()
                if row["idempotency_key"] != idempotency_key:
                    raise HTTPException(409, "order_number already received under a different idempotency key") from None
                erp_id = row["erp_order_id"]
        body = {"erp_order_id": erp_id, "order_number": number, "status": "received"}

        if fault == "timeout_after_commit":
            # The classic 'uncertain completion': the PO is stored but the caller never sees the response.
            if created:
                background.add_task(send_callback, "order.acknowledged", {"order_number": number, "erp_order_id": erp_id}, False)
            time.sleep((faults.delay_ms or 15000) / 1000)
            raise HTTPException(504, "gateway timeout after commit")
        if not created:
            store.bump("duplicates_prevented")
            response.status_code = 200
            response.headers["Idempotent-Replay"] = "true"
            return body
        response.status_code = 201
        background.add_task(send_callback, "order.acknowledged", {"order_number": number, "erp_order_id": erp_id}, fault == "duplicate_events")
        return body

    @app.get("/erp/v1/purchase-orders")
    def list_pos() -> dict[str, Any]:
        with store.conn() as c:
            rows = c.execute("SELECT erp_order_id, order_number, status, received_at FROM purchase_orders ORDER BY received_at DESC LIMIT 200").fetchall()
        return {"items": [dict(r) for r in rows]}

    @app.get("/erp/v1/purchase-orders/{erp_order_id}")
    def get_po(erp_order_id: str) -> dict[str, Any]:
        apply_fault(faults.take()) if faults.snapshot()["mode"] in ("http_500", "unavailable") else None
        with store.conn() as c:
            row = c.execute("SELECT * FROM purchase_orders WHERE erp_order_id=?", (erp_order_id,)).fetchone()
        if not row:
            raise HTTPException(404, "unknown ERP order")
        return {**{k: row[k] for k in ("erp_order_id", "order_number", "status", "received_at")}, "payload": json.loads(row["payload"])}

    @app.get("/erp/v1/inventory/changes")
    def inventory_changes(after: int = 0) -> dict[str, Any]:
        apply_fault(faults.take()) if faults.snapshot()["mode"] in ("http_500", "unavailable") else None
        with store.conn() as c:
            rows = c.execute("SELECT change_id, sku, delta, reason, created_at FROM inventory_changes WHERE change_id>? ORDER BY change_id LIMIT 500", (after,)).fetchall()
        return {"changes": [dict(r) for r in rows]}

    @app.get("/erp/v1/inventory")
    def inventory_snapshot() -> dict[str, Any]:
        with store.conn() as c:
            rows = c.execute("SELECT sku, SUM(delta) AS net_receipts FROM inventory_changes GROUP BY sku").fetchall()
        return {"items": [dict(r) for r in rows]}

    # ----------------------------------------------------------------- admin / control plane
    @app.post("/erp/v1/admin/goods-receipt")
    def goods_receipt(body: dict[str, Any], x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_admin(x_admin_token)
        qty = int(body.get("quantity", 0))
        if not body.get("sku") or qty == 0:
            raise HTTPException(422, "sku and non-zero quantity required")
        with store.conn() as c:
            cur = c.execute("INSERT INTO inventory_changes(sku,delta,reason,created_at) VALUES(?,?,?,?)",
                            (body["sku"], qty, body.get("reason", "Goods receipt"), now_iso()))
        return {"change_id": cur.lastrowid}

    @app.post("/erp/v1/admin/orders/{erp_order_id}/status")
    def progress(erp_order_id: str, body: dict[str, str], background: BackgroundTasks, x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_admin(x_admin_token)
        status = body.get("status", "")
        event = {"acknowledged": "order.acknowledged", "shipped": "order.shipped", "delivered": "order.delivered"}.get(status)
        if not event:
            raise HTTPException(422, "status must be acknowledged, shipped or delivered")
        with store.conn() as c:
            row = c.execute("SELECT order_number FROM purchase_orders WHERE erp_order_id=?", (erp_order_id,)).fetchone()
            if not row:
                raise HTTPException(404, "unknown ERP order")
            c.execute("UPDATE purchase_orders SET status=? WHERE erp_order_id=?", (status, erp_order_id))
        dup = faults.snapshot()["mode"] == "duplicate_events"
        background.add_task(send_callback, event, {"order_number": row["order_number"], "erp_order_id": erp_order_id}, dup)
        return {"erp_order_id": erp_order_id, "status": status, "duplicate_callback": dup}

    @app.get("/erp/v1/admin/faults")
    def get_faults(x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_admin(x_admin_token)
        return {**faults.snapshot(), "available_modes": sorted(FAULT_MODES)}

    @app.put("/erp/v1/admin/faults")
    def put_faults(cfg: dict[str, Any], x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_admin(x_admin_token)
        faults.configure(cfg)
        log.info("faults configured: %s", faults.snapshot())
        return faults.snapshot()

    @app.get("/erp/v1/admin/stats")
    def stats(x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
        require_admin(x_admin_token)
        with store.conn() as c:
            counters = {r["name"]: r["value"] for r in c.execute("SELECT * FROM counters")}
            n = c.execute("SELECT COUNT(*) FROM purchase_orders").fetchone()[0]
        return {"purchase_orders_stored": n, "po_requests": counters.get("po_requests", 0),
                "duplicates_prevented": counters.get("duplicates_prevented", 0), "faults": faults.snapshot()}

    @app.post("/erp/v1/admin/reset")
    def reset(x_admin_token: str | None = Header(default=None)) -> dict[str, str]:
        require_admin(x_admin_token)
        store.reset()
        faults.configure({"mode": "none"})
        return {"status": "reset"}

    @app.exception_handler(HTTPException)
    async def _h(_: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": {"status": exc.status_code, "message": exc.detail}}, headers=exc.headers)

    return app


app = create_app()
