"""Background worker: dispatches the outbox and expires stale reservations. Runs embedded or as its own process."""
from __future__ import annotations

import logging
import threading
import time

from forge_api.core.config import get_settings
from forge_api.core.db import get_sessionmaker
from forge_api.modules.integration.dispatcher import process_batch
from forge_api.modules.integration.erp_client import ErpClient
from forge_api.modules.inventory.service import expire_stale

log = logging.getLogger("forge.worker")


def make_client() -> ErpClient:
    s = get_settings()
    return ErpClient(s.erp_base_url, timeout=s.erp_timeout_seconds, admin_token=s.erp_admin_token)


def run_once() -> None:
    sf = get_sessionmaker()
    process_batch(sf, make_client())
    with sf() as db, db.begin():
        n = expire_stale(db)
        if n:
            log.info("expired reservations", extra={"ctx": {"count": n}})


def run_forever(stop: threading.Event | None = None) -> None:
    s = get_settings()
    stop = stop or threading.Event()
    log.info("worker started")
    while not stop.is_set():
        try:
            run_once()
        except Exception:  # noqa: BLE001 - a worker must survive any single failure
            log.exception("worker iteration failed")
        stop.wait(s.worker_poll_seconds)


if __name__ == "__main__":  # python -m forge_api.modules.integration.worker
    from forge_api.core.logging import configure_logging
    configure_logging()
    run_forever()
    time.sleep(0)
