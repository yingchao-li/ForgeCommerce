#!/usr/bin/env bash
# Start the whole stack: database check, migrations, demo data, API, ERP simulator, storefront, admin.
set -euo pipefail
cd "$(dirname "$0")"
if [ "$(uname -s)" = "Darwin" ] && command -v brew >/dev/null 2>&1; then
  for f in postgresql@16 node@22 python@3.12; do [ -d "$(brew --prefix "$f" 2>/dev/null)/bin" ] && export PATH="$(brew --prefix "$f")/bin:$PATH"; done
fi
[ -f .run/db.env ] && . ./.run/db.env
[ -n "${DATABASE_URL:-}" ] || { echo "ERROR: run ./setup.sh first." >&2; exit 1; }
if [ "${FORGE_MANAGED_PG:-0}" = 1 ]; then
  brew services start postgresql@16 >/dev/null 2>&1 || true
  for _ in $(seq 1 30); do pg_isready -q -h 127.0.0.1 -p 5432 && break; sleep 1; done
fi
./stop.sh >/dev/null 2>&1 || true
infrastructure/scripts/local-stack.sh
sleep 3
for svc in erp api storefront admin; do
  if ! kill -0 "$(cat ".run/$svc.pid" 2>/dev/null)" 2>/dev/null; then
    echo "ERROR: $svc exited right after starting. Last log lines (.run/$svc.log):" >&2; tail -n 15 ".run/$svc.log" >&2; exit 1
  fi
done
for _ in $(seq 1 30); do curl -fs http://127.0.0.1:8000/health >/dev/null 2>&1 && break; sleep 1; done
curl -fs http://127.0.0.1:8000/health >/dev/null 2>&1 || { echo "ERROR: the API did not become healthy. See .run/api.log" >&2; exit 1; }
cat <<'MSG'

ForgeCommerce is running  (demo platform, synthetic data)
  Storefront   http://localhost:3000   (pick a demo persona, no password)
  Admin        http://localhost:3001   (Platform Operator)
  API docs     http://localhost:8000/docs
Stop with ./stop.sh      Live checks: apps/api/.venv/bin/python tests/smoke/live_smoke.py
MSG
