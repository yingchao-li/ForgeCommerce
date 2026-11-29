#!/usr/bin/env bash
# Docker-free local stack: API :8000, ERP simulator :9000, storefront :3000, admin :3001.
# Secrets are generated per run into .run/ (git-ignored); nothing is committed.
# Requires: a reachable PostgreSQL (DATABASE_URL), the API venv (apps/api/.venv) and built frontends.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; RUN="$ROOT/.run"; mkdir -p "$RUN"
: "${DATABASE_URL:?set DATABASE_URL, e.g. postgresql+psycopg://user:pass@127.0.0.1:5432/forgecommerce}"
gen() { python3 -c 'import secrets;print(secrets.token_urlsafe(40))'; }
[ -f "$RUN/secrets.env" ] || { printf 'JWT_SECRET=%s\nERP_ADMIN_TOKEN=%s\nERP_CALLBACK_SECRET=%s\n' "$(gen)" "$(gen)" "$(gen)" > "$RUN/secrets.env"; chmod 600 "$RUN/secrets.env"; }
set -a; . "$RUN/secrets.env"; set +a
export DATABASE_URL DEMO_MODE=true ERP_BASE_URL=http://127.0.0.1:9000 RUN_EMBEDDED_WORKER=true
export FORGE_CALLBACK_URL=http://127.0.0.1:8000/api/v1/integration/erp/events ERP_DB_PATH="$RUN/erp.db"
VENV="$ROOT/apps/api/.venv/bin"
[ -x "$VENV/uvicorn" ] || { echo "ERROR: API virtualenv missing. Run: cd apps/api && python3 -m venv .venv && .venv/bin/pip install -e ../erp-simulator -e '.[dev]'" >&2; exit 1; }
for n in storefront admin; do
  [ -f "$ROOT/apps/$n/.next/standalone/server.js" ] || { echo "ERROR: $n is not built. Build it first (storefront: npm ci && npm run build; admin: pnpm install --frozen-lockfile && pnpm build)." >&2; exit 1; }
done
echo "Checking the database ..."
"$VENV/python" - <<'PY' || { echo "ERROR: cannot connect to the database in DATABASE_URL. Is PostgreSQL running and does the database exist? (macOS: brew services start postgresql@16 && createdb forgecommerce)" >&2; exit 1; }
import os, sys, psycopg
try:
    psycopg.connect(os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://"), connect_timeout=5).close()
except Exception as exc:
    print(f"  {type(exc).__name__}: {exc}", file=sys.stderr); sys.exit(1)
PY
busy=0
for spec in "8000:API" "9000:ERP simulator" "3000:storefront" "3001:admin"; do
  port="${spec%%:*}"; name="${spec#*:}"
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    pid="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -t 2>/dev/null | head -1 || true)"
    cmd=""; [ -n "$pid" ] && cmd="$(ps -o command= -p "$pid" 2>/dev/null | cut -c1-90 || true)"
    echo "ERROR: port $port ($name) is already in use${pid:+ by PID $pid ($cmd)}. Run: bash stop.sh --force   (or kill ${pid:-the process} yourself)" >&2
    busy=1
  fi
done
[ "$busy" = 0 ] || exit 1
cd "$ROOT/apps/api"
"$VENV/alembic" upgrade head || { echo "ERROR: database migration failed; nothing was started." >&2; exit 1; }
"$VENV/python" -m forge_api.seed || echo "note: seeding reported a problem or the database is already seeded; continuing."
start() { name=$1; shift; nohup "$@" > "$RUN/$name.log" 2>&1 & echo $! > "$RUN/$name.pid"; echo "started $name (pid $(cat "$RUN/$name.pid"))"; }
cd "$ROOT/apps/erp-simulator" && start erp "$VENV/uvicorn" erp_sim.main:app --host 127.0.0.1 --port 9000
cd "$ROOT/apps/api" && start api "$VENV/uvicorn" forge_api.main:app --host 127.0.0.1 --port 8000
for app in storefront:3000 admin:3001; do n=${app%%:*}; p=${app##*:}; d="$ROOT/apps/$n"
  mkdir -p "$d/.next/standalone/.next"; rm -rf "$d/.next/standalone/.next/static"; cp -r "$d/.next/static" "$d/.next/standalone/.next/static"
  [ -d "$d/public" ] && { rm -rf "$d/.next/standalone/public"; cp -r "$d/public" "$d/.next/standalone/public"; }
  cd "$d/.next/standalone"; PORT=$p HOSTNAME=127.0.0.1 start "$n" node server.js; done
echo "logs in $RUN; stop with: kill \$(cat $RUN/*.pid)"
