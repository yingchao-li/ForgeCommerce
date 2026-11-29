# End-to-end tests (Playwright)
Covers the 8 required workflows: login/account (01), search/filter/compare (02), customer pricing (03), quote submission + approval (04/05), order creation (06), inventory reservation – scenario A (07), ERP failure and recovery – scenario B (08).

```bash
# 1. start the stack:  docker compose up --build      (or infrastructure/scripts/local-stack.sh)
# 2. in tests/e2e:
npm ci && npm run install:browsers && npm test
```
Each spec resets the demo dataset through the operator API (`POST /admin/demo/reset`, demo mode only).

> **Status:** these specs were written against the real UI labels but **have not been executed** in the build environment (no browser binary could be installed there). Treat them as unverified until CI's `e2e` job has run them; expect selector adjustments.
