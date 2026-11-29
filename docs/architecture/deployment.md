# Deployment view

```mermaid
flowchart TB
  subgraph host["Docker host (docker-compose.yml)"]
    sf["storefront :3000<br/>node standalone"]
    ad["admin :3001<br/>node standalone"]
    api["api :8000<br/>uvicorn + embedded outbox worker"]
    erp["erp-simulator :9000<br/>uvicorn + SQLite volume"]
    db[("db: postgres:16-alpine<br/>volume pgdata")]
  end
  browser(["Browser"]) --> sf
  browser --> ad
  browser -- "/api/v1 (same-origin proxy)" --> sf
  sf -- "rewrite /api/v1/*" --> api
  ad -- "rewrite /api/v1/*" --> api
  api --> db
  api --> erp
  erp --> api
```

* Secrets come from `.env` (git-ignored), created by `infrastructure/scripts/bootstrap-env.sh`; the stack refuses to start with blank secrets.
* Migrations run on API start (`alembic upgrade head`); demo seeding only when `SEED_ON_START=true`.
* The outbox worker runs inside the API process (`RUN_EMBEDDED_WORKER`). With several API replicas it stays safe because rows are claimed with `FOR UPDATE SKIP LOCKED` plus a lease.
* **Validation status:** the compose file and Dockerfiles were authored but *not executed* (no Docker daemon was available). The Docker-free equivalent `infrastructure/scripts/local-stack.sh` *was* executed; see `docs/testing/TEST_REPORT.md`.
