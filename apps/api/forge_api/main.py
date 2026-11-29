from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from forge_api.core.config import get_settings
from forge_api.core.db import get_engine
from forge_api.core.errors import install_error_handlers
from forge_api.core.logging import RequestContextMiddleware, configure_logging
from forge_api.modules.admin.router import router as admin_router
from forge_api.modules.catalog.router import router as catalog_router
from forge_api.modules.identity.router import router as identity_router
from forge_api.modules.integration.router import router as integration_router
from forge_api.modules.inventory.router import router as inventory_router
from forge_api.modules.orders.router import router as orders_router
from forge_api.modules.pricing.router import router as pricing_router
from forge_api.modules.quotes.router import router as quotes_router

API_PREFIX = "/api/v1"  # ADR-0007: URI versioning; breaking changes ship as /api/v2 alongside v1


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    stop = threading.Event()
    worker = None
    if get_settings().run_embedded_worker:
        from forge_api.modules.integration.worker import run_forever
        worker = threading.Thread(target=run_forever, args=(stop,), daemon=True, name="forge-worker")
        worker.start()
    yield
    stop.set()
    if worker:
        worker.join(timeout=5)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(
        title="ForgeCommerce API", version="1.0.0", lifespan=lifespan,
        description="Industrial B2B procurement platform. Synthetic demonstration data; not affiliated with any real company.",
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID", "Idempotent-Replay"])
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)
    for r in (identity_router, catalog_router, pricing_router, inventory_router, orders_router, quotes_router, integration_router, admin_router):
        app.include_router(r, prefix=API_PREFIX)

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", tags=["ops"])
    def ready() -> dict[str, str]:
        with get_engine().connect() as c:
            c.execute(text("select 1"))
        return {"status": "ready", "database": "up"}

    logging.getLogger("forge").info("api configured", extra={"ctx": {"demo_mode": settings.demo_mode, "env": settings.environment}})
    return app


app = create_app()
