"""Test harness: a REAL PostgreSQL (schema built by Alembic migrations, seeded with the demo dataset) and a REAL
ERP simulator served over HTTP on a local port. Nothing is mocked at the persistence or integration boundary."""
from __future__ import annotations

import os
import socket
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


ERP_PORT = _free_port()
TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://forge@127.0.0.1:54329/forge_test")
os.environ.update({
    "DATABASE_URL": TEST_DB, "JWT_SECRET": "test-secret-test-secret-test-secret-123456", "DEMO_MODE": "true",
    "ERP_BASE_URL": f"http://127.0.0.1:{ERP_PORT}", "ERP_ADMIN_TOKEN": "test-admin-token", "ERP_CALLBACK_SECRET": "test-callback-secret",
    "ERP_TIMEOUT_SECONDS": "1.0", "OUTBOX_MAX_ATTEMPTS": "4", "OUTBOX_BACKOFF_BASE_SECONDS": "2", "OUTBOX_BACKOFF_CAP_SECONDS": "60",
    "RUN_EMBEDDED_WORKER": "false",
})

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, select, text  # noqa: E402

from forge_api.core.config import Settings, get_settings  # noqa: E402
from forge_api.core.db import get_sessionmaker  # noqa: E402
from forge_api.main import create_app  # noqa: E402
from forge_api.modules.catalog.models import Product  # noqa: E402
from forge_api.modules.identity.models import User  # noqa: E402
from forge_api.modules.integration.erp_client import ErpClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def database() -> Iterator[None]:
    """Fresh schema from the real Alembic migrations + deterministic demo seed."""
    from alembic.config import Config

    from alembic import command
    engine = create_engine(TEST_DB, isolation_level="AUTOCOMMIT")
    with engine.connect() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    command.upgrade(cfg, "head")
    from forge_api.seed import seed_if_empty
    assert seed_if_empty()
    yield


@pytest.fixture(scope="session")
def app(database):  # type: ignore[no-untyped-def]
    return create_app()


@pytest.fixture(scope="session")
def client(app) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db(database):  # type: ignore[no-untyped-def]
    with get_sessionmaker()() as s:
        yield s


@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture(scope="session")
def erp_server(tmp_path_factory: pytest.TempPathFactory):  # type: ignore[no-untyped-def]
    import uvicorn
    from erp_sim.main import create_app as create_erp
    os.environ["FORGE_CALLBACK_URL"] = ""  # callbacks are exercised separately with signed payloads
    erp_app = create_erp(str(tmp_path_factory.mktemp("erp") / "erp.db"))
    server = uvicorn.Server(uvicorn.Config(erp_app, host="127.0.0.1", port=ERP_PORT, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        try:
            if httpx.get(f"http://127.0.0.1:{ERP_PORT}/health", timeout=0.5).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    yield erp_app
    server.should_exit = True
    t.join(timeout=5)


@pytest.fixture
def erp(erp_server):  # type: ignore[no-untyped-def]
    """Clean, healthy ERP for each test."""
    erp_server.state.store.reset()
    erp_server.state.faults.configure({"mode": "none"})
    return erp_server


@pytest.fixture
def erp_client(settings: Settings) -> ErpClient:
    return ErpClient(settings.erp_base_url, timeout=settings.erp_timeout_seconds, admin_token=settings.erp_admin_token)


_TOKENS: dict[str, str] = {}


@pytest.fixture(scope="session")
def auth(client: TestClient) -> Callable[[str], dict[str, str]]:
    def _auth(persona: str) -> dict[str, str]:
        if persona not in _TOKENS:
            r = client.post("/api/v1/auth/demo-login", json={"persona": persona})
            assert r.status_code == 200, r.text
            _TOKENS[persona] = r.json()["access_token"]
        return {"Authorization": f"Bearer {_TOKENS[persona]}"}
    return _auth


def make_product(db, stock: int, price: str = "100.00", sku: str | None = None) -> Product:  # type: ignore[no-untyped-def]
    from decimal import Decimal

    from forge_api.modules.catalog.models import Category
    from forge_api.modules.inventory.models import InventoryItem
    cat = db.execute(select(Category).where(Category.slug == "zz-test-fixtures")).scalar_one_or_none()
    if cat is None:  # fixture products live in their own category so they never distort real catalogue counts
        cat = Category(name="ZZ Test fixtures", slug="zz-test-fixtures", sort_order=999)
        db.add(cat)
        db.flush()
    p = Product(sku=sku or f"T-{uuid.uuid4().hex[:8].upper()}", name="Test product", brand="TestBrand", description="", category_id=cat.id,
                base_price=Decimal(price), specs={}, image_key="generic")
    db.add(p)
    db.flush()
    db.add(InventoryItem(product_id=p.id, on_hand=stock, reserved=0, reorder_level=1))
    db.commit()
    return p


def user_by_email(db, email: str) -> User:  # type: ignore[no-untyped-def]
    return db.execute(select(User).where(User.email == email)).scalar_one()


SHIP = {"company": "Test GmbH", "street": "Teststr. 1", "postal_code": "90402", "city": "Nürnberg", "country": "DE"}
ALPHA_BUYER = "alpha-buyer"
