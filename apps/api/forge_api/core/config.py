"""Environment-based configuration. No secrets live in source control."""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+psycopg://forge:forge@localhost:5432/forgecommerce"

    # Required: the API refuses to start without a strong signing secret.
    jwt_secret: str = Field(min_length=32)
    jwt_ttl_minutes: int = 480

    demo_mode: bool = True
    # Optional: enables password login for seeded demo users. Unset => password login disabled.
    seed_user_password: str | None = None

    erp_base_url: str = "http://localhost:9000"
    erp_timeout_seconds: float = 5.0
    erp_admin_token: str = Field(default="", description="Shared token for ERP simulator admin endpoints")
    erp_callback_secret: str = Field(default="", description="HMAC secret for inbound ERP events")

    outbox_max_attempts: int = 8
    outbox_backoff_base_seconds: float = 2.0
    outbox_backoff_cap_seconds: float = 300.0
    outbox_batch_size: int = 10

    reservation_ttl_minutes: int = 15
    run_embedded_worker: bool = False
    worker_poll_seconds: float = 2.0

    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
