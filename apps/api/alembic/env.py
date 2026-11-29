from __future__ import annotations

import os

from sqlalchemy import create_engine, pool

import forge_api.db_models  # noqa: F401  (register all models)
from alembic import context
from forge_api.core.db import Base

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    # Alembic only needs the DB URL, so it must not require the full app settings (JWT secret etc.).
    return os.environ.get("DATABASE_URL") or "postgresql+psycopg://forge:forge@localhost:5432/forgecommerce"


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
