# ForgeCommerce — Industrial Procurement & ERP Integration Platform

A portfolio-grade B2B procurement platform: multi-tenant catalog with **contract pricing**, **RFQ → approval → order** workflow, **transactional inventory reservation**, and a **fault-tolerant ERP integration** (outbox, retries, idempotency) against a separate ERP simulator.

> **Demo platform.** All data is synthetic. No payment processing. Not affiliated with any real company; no third-party branding. See `docs/design/demo-mode.md`.

## What is in the repo
| Path | Content |
|---|---|
| `apps/api` | FastAPI modular monolith (SQLAlchemy 2, Alembic, PostgreSQL), `/api/v1` |
| `apps/erp-simulator` | Separate ERP service with fault injection (timeout, 500, unavailable, delay, duplicate events, timeout-after-commit, flaky) |
| `apps/storefront` | Customer portal (Next.js) – 12 pages |
| `apps/admin` | Admin console (Next.js, Chronicle-based) – 10 pages |
| `packages/api-contracts` | Exported `openapi.json` (guarded by a contract test) |
| `packages/design-tokens` | Light-theme tokens + drift check |
| `tests/e2e`, `tests/smoke` | Playwright specs (**not yet executed**), live HTTP smoke test (executed) |
| `docs/` | C4, ERD, integration flow, deployment, 10 ADRs, design + test report |

## Run it

### Option A – Docker Compose (authored, **not yet run by the author**: no Docker was available)
```bash
./infrastructure/scripts/bootstrap-env.sh      # creates .env with random secrets
docker compose up --build
```
Storefront http://localhost:3000 · Admin http://localhost:3001 · API docs http://localhost:8000/docs · ERP simulator http://localhost:9000

### Option B – without Docker (this path **was** executed on Linux; the Homebrew steps are untested on macOS)
Only prerequisite: [Homebrew](https://brew.sh) on macOS (or Node 20+, Python 3.12/3.13 and a running PostgreSQL elsewhere, with `DATABASE_URL` set).
```bash
bash setup.sh
```
```bash
bash run.sh
```
`setup.sh` installs PostgreSQL 16, Node 22, Python 3.12 and pnpm, creates the databases and the virtualenv, installs dependencies and builds both frontends; it is idempotent. `run.sh` checks prerequisites, migrates, seeds and starts all four services (secrets are generated into the git-ignored `.run/`); `bash stop.sh` stops them. Optional live check: `apps/api/.venv/bin/python tests/smoke/live_smoke.py`. More detail: `quick-start.md`.

Open the storefront and pick a persona (no password): **Buyer Alpha, Approver Alpha, Company Admin Alpha, Buyer Beta**. The admin console offers the **Platform Operator**.

## The three flagship scenarios
| | Try it | Automated proof |
|---|---|---|
| **A** Concurrent last unit | Two buyers (Alpha & Beta) check out `FC-DEMO-LAST-UNIT` (1 in stock) at once: one gets `201`, the other `409 INSUFFICIENT_STOCK` | `test_scenario_a_concurrent_inventory.py` (11), live smoke, E2E 07 (unrun) |
| **B** ERP failure recovery | Admin → ERP Integration Monitor → inject `http_500`; place an order (accepted, `retrying`); restore → `synced` | `test_scenario_b_erp_failure_recovery.py` (12), live smoke, E2E 08 (unrun) |
| **C** Cross-tenant pricing security | Alpha and Beta see different contract prices for `KD-FC-0750`; foreign ids → 404/403 | `test_scenario_c_tenant_isolation.py` (12), live smoke, E2E 03 (unrun) |

## Tests (what was really run) – details in `docs/testing/TEST_REPORT.md`
```bash
cd apps/api && pytest                                   # 136 tests, real PostgreSQL + ERP simulator
cd apps/erp-simulator && pytest                         # 8 tests
cd apps/storefront && npm test && npm run lint && npm run build
cd apps/admin && pnpm test && pnpm lint && pnpm build
node packages/design-tokens/check-tokens.mjs
cd tests/e2e && npm ci && npm run install:browsers && npm test   # needs the running stack
```
Backend tests need `TEST_DATABASE_URL` (default `postgresql+psycopg://forge@127.0.0.1:54329/forge_test`).

## Key design decisions (ADRs in `docs/adr`)
Modular monolith · tenant derived from the authenticated user · atomic conditional `UPDATE` for stock · idempotency keys for orders · transactional outbox for the ERP · subject-only JWT, `sessionStorage` token · `/api/v1` + error envelope · separate storefront/admin apps · no Redis · tests against real PostgreSQL.

## Honest limitations
* **No browser-level verification:** Playwright specs exist but were never executed; no screenshots were taken; the UI was type-checked, linted, built, served and unit-tested in jsdom only.
* Docker Compose, the Dockerfiles and the GitHub Actions workflow were written but never run.
* Quotes are approved in the storefront; the admin console shows them read-only.
* The outbox worker is embedded in the API process; tenant isolation has no PostgreSQL RLS second line of defence; API TypeScript types are hand-written (not generated from OpenAPI).
* The Epic E-commerce Starter licence file was missing upstream – see `THIRD_PARTY_NOTICES.md` before redistributing.
* Demo authentication is passwordless by design and must never be enabled in production (`DEMO_MODE=false`).

## Licence
MIT (own code) – third-party components in `THIRD_PARTY_NOTICES.md`.
