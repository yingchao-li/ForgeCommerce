# Test report

Only results that were **actually executed** are listed as passed. Environment: aarch64 Linux VM, no Docker daemon, no root, PostgreSQL 16 via an embedded binary (`@embedded-postgres`), Node 22, Python 3.12. Date of the runs: 2026-11-28.

## Executed – results

| Suite | Command | Result |
|---|---|---|
| Backend (unit, DB integration, contract, authorization, tenant isolation, concurrency, ERP retry/idempotency, state transitions, architecture) | `pytest` in `apps/api`, real PostgreSQL + real ERP simulator over HTTP | **136 passed**, 3 consecutive runs, 91 % line coverage |
| – scenario A (concurrent last unit) | `test_scenario_a_concurrent_inventory.py` | 11 passed |
| – scenario B (ERP failure + recovery) | `test_scenario_b_erp_failure_recovery.py` | 12 passed |
| – scenario C (cross-tenant security) | `test_scenario_c_tenant_isolation.py` | 12 passed |
| – state machines / pricing / security primitives | `tests/unit/*` | 40 / 10 / 9 passed |
| – OpenAPI contract (committed spec == live spec) | `tests/contract` | 3 passed |
| – architecture fitness (acyclic domain layer) | `tests/unit/test_architecture.py` | 4 passed |
| ERP simulator | `pytest apps/erp-simulator/tests` | 8 passed |
| Backend lint / types | `ruff check`, `mypy forge_api` | clean / no issues in 59 files |
| Migrations | `alembic upgrade head` on empty DB, then `alembic check` | applied; "No new upgrade operations detected" |
| Dependency audits | `pip-audit`, `npm audit --omit=dev`, `pnpm audit --prod` | **Initially found issues**: storefront was on Next.js 16.2.3 (critical advisories), zod 4.3.6 (high) and the `shadcn` CLI listed as a runtime dependency. Fixed: Next → 16.4.6, zod → 4.6.7, `shadcn` moved to devDependencies. Re-run: **0 known vulnerabilities** in all three. Storefront re-verified after the upgrade (tsc, eslint, 13 tests, build). |
| Storefront | `eslint`, `tsc --noEmit`, `vitest run`, `next build` | clean; **13 tests passed on 28 Nov, 14 on the re-run of 29 Nov** (format, compare store, badges, address/order form validation, API client incl. sessionStorage-only token); build OK, 15 routes |
| Admin | `eslint`, `tsc --noEmit`, `vitest run`, `next build` | clean; **3 tests passed**; build OK |
| Design tokens | `node packages/design-tokens/check-tokens.mjs` | consistent, light only |
| **Live stack smoke** (real Postgres + API + ERP simulator + both built frontends served) | `infrastructure/scripts/local-stack.sh` then `python tests/smoke/live_smoke.py` | **14/14 checks passed** over HTTP: personas, operator role gate, per-tenant contract prices, 403 on foreign `company_id`, RFQ→submit→review→approve, author/role gates, idempotent convert (201 then 200), cross-tenant order 404, last-unit race (`[201, 409]`), ERP `http_500` outage → order kept (`retrying`) → recovery → `synced` with ERP reference. The frontends answered HTTP 200 on `/`, `/catalog`, `/sign-in`. |

## NOT executed – be sceptical of these

| Item | Why not run | Status |
|---|---|---|
| **Playwright E2E (13 tests, 8 workflows)** in `tests/e2e` | No browser binary could be installed in the build VM (Playwright CDN blocked; the available arm64 Chromium route was not permitted). `playwright test --list` and `tsc` succeed, so the specs compile and are discovered. | **Written, never run.** Selectors may need adjustment. |
| **Screenshots / visual verification of any page** | Needs a browser. | **None taken.** The UI has been type-checked, linted, built and served, but nobody has looked at it rendered. |
| Client-side behaviour in a real browser (hydration, focus order, toasts, layout, keyboard use) | Needs a browser. | Unverified beyond jsdom component tests. |
| `docker-compose.yml` and the four Dockerfiles | No Docker daemon. YAML parses; contents were not built or started. | **Unverified.** |
| GitHub Actions workflow | Not pushed to GitHub. Each command was run locally (see above) except `gitleaks`, Docker and Playwright steps. | **Unverified as a workflow.** |
| Secret scan | `gitleaks` was not available offline; secrets are kept out by construction (`.env`, `.run/` git-ignored, bootstrap script generates random values). | Manual review only. |
| Admin component tests | Only a small unit test file exists for admin. | Coverage gap. |
| Load/performance, accessibility audit (axe), cross-browser | Out of scope. | Not done. |


## Visual verification (29 Nov 2026)

The stack was driven by hand through the Claude desktop built-in browser (1440x900 and 375x812) against the seeded demo data; 54 screenshots are in `screenshots/` (storefront, admin, scenarios A/B/C, see its README).
This was the first time the UI was rendered and looked at. Findings:

* Fixed: cart/quote/order/catalog two-column grids used `1fr` (min-content) and overflowed on narrow viewports (cart at ~1100 px, catalog filters on mobile); now `minmax(0,1fr)`; status badges truncate instead of forcing width.
* Observed, not fixed: admin command-palette search returned "Nothing found" for the SKU `KD-FC` (it may only search orders/customers); timeline labels read "Erp synced".
* Still not executed: Playwright specs, Docker/compose, GitHub Actions.
