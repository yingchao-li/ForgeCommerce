#!/usr/bin/env bash
# ForgeCommerce one-shot environment setup (macOS with Homebrew; also works on Linux if the tools already exist).
# Safe to re-run: every step checks what is already done.
#   ./setup.sh             install everything, build the apps
#   ./setup.sh --rebuild   additionally rebuild both frontends
#   DATABASE_URL=...       use your own PostgreSQL instead of the Homebrew one
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"
REBUILD=0; [ "${1:-}" = "--rebuild" ] && REBUILD=1
OS="$(uname -s)"
DB_NAME="${FORGE_DB_NAME:-forgecommerce}"
EXTERNAL_DB=0; [ -n "${DATABASE_URL:-}" ] && EXTERNAL_DB=1

say() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- 0. leftovers of the original templates
if [ -f infrastructure/scripts/stale-files.txt ]; then
  stale=0; while IFS= read -r f; do [ -e "$f" ] && stale=$((stale+1)); done < infrastructure/scripts/stale-files.txt
  [ "$stale" = 0 ] || die "$stale leftover template file(s) from an early sync are still in apps/storefront or apps/admin and would break the build. Run: bash infrastructure/scripts/clean-stale.sh --apply   (it only MOVES them to _stale_template_files/), then run ./setup.sh again."
fi

# ---------------------------------------------------------------- 1. system packages
if [ "$OS" = "Darwin" ]; then
  command -v brew >/dev/null 2>&1 || die "Homebrew is required. Install it from https://brew.sh, open a new terminal, then run ./setup.sh again."
  FORMULAS="node@22 python@3.12"
  [ "$EXTERNAL_DB" = 0 ] && FORMULAS="postgresql@16 $FORMULAS"
  say "Installing system packages with Homebrew: $FORMULAS"
  for f in $FORMULAS; do
    brew list --formula "$f" >/dev/null 2>&1 || brew install "$f"
  done
  for f in $FORMULAS; do export PATH="$(brew --prefix "$f")/bin:$PATH"; done   # these formulas are keg-only
fi

command -v node >/dev/null 2>&1 || die "Node.js is missing (need 20+; 22 recommended)."
node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 20 ? 0 : 1)' || die "Node.js $(node -v) is too old; need 20+."
PY="$(command -v python3.12 || command -v python3.13 || true)"
[ -n "$PY" ] || die "Python 3.12 or 3.13 is missing."

# ---------------------------------------------------------------- 2. PostgreSQL
mkdir -p .run
if [ "$EXTERNAL_DB" = 1 ]; then
  say "Using the PostgreSQL from DATABASE_URL (not installing one)"
  DB_URL="$DATABASE_URL"
else
  [ "$OS" = "Darwin" ] || die "Set DATABASE_URL to a running PostgreSQL (e.g. postgresql+psycopg://user@127.0.0.1:5432/forgecommerce)."
  say "Starting PostgreSQL 16 and creating the databases"
  brew services start postgresql@16 >/dev/null
  for _ in $(seq 1 30); do pg_isready -q -h 127.0.0.1 -p 5432 && break; sleep 1; done
  pg_isready -q -h 127.0.0.1 -p 5432 || die "PostgreSQL did not start. Look at: brew services list   and   tail \$(brew --prefix)/var/log/postgresql@16.log"
  for db in "$DB_NAME" forge_test; do
    if ! psql -h 127.0.0.1 -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$db'" 2>/dev/null | grep -q 1; then
      createdb -h 127.0.0.1 "$db" || die "Could not create database '$db'. Is another PostgreSQL (e.g. Postgres.app) already using port 5432?"
    fi
  done
  DB_URL="postgresql+psycopg://$USER@127.0.0.1:5432/$DB_NAME"
fi
printf 'export DATABASE_URL=%q\nexport FORGE_MANAGED_PG=%s\n' "$DB_URL" "$([ "$EXTERNAL_DB" = 1 ] && echo 0 || echo 1)" > .run/db.env

# ---------------------------------------------------------------- 3. Python backend
VENV="$ROOT/apps/api/.venv"
if [ -x "$VENV/bin/python" ]; then
  v="$("$VENV/bin/python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  case "$v" in 3.12|3.13) ;; *) say "Recreating the API virtualenv (found Python $v, tested with 3.12/3.13)"; rm -rf "$VENV" ;; esac
fi
[ -x "$VENV/bin/python" ] || { say "Creating the API virtualenv with $("$PY" --version)"; "$PY" -m venv "$VENV"; }
say "Installing backend dependencies"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -e "$ROOT/apps/erp-simulator" -e "$ROOT/apps/api[dev]"

# ---------------------------------------------------------------- 4. Frontends
if ! command -v pnpm >/dev/null 2>&1; then
  say "Installing pnpm"
  { corepack enable && corepack prepare pnpm@10.33.2 --activate; } >/dev/null 2>&1 || npm install -g pnpm@10.33.2
fi
command -v pnpm >/dev/null 2>&1 || die "pnpm could not be installed. Try: npm install -g pnpm@10.33.2"

if [ "$REBUILD" = 1 ] || [ ! -f apps/storefront/.next/standalone/server.js ]; then
  say "Installing and building the storefront (about 1-2 minutes)"
  (cd apps/storefront && npm ci --no-audit --no-fund && npm run build)
else say "Storefront already built (use --rebuild to force)"; fi

if [ "$REBUILD" = 1 ] || [ ! -f apps/admin/.next/standalone/server.js ]; then
  say "Installing and building the admin console (about 1-2 minutes)"
  (cd apps/admin && pnpm install --frozen-lockfile && pnpm build)
else say "Admin console already built (use --rebuild to force)"; fi

say "Done. Next:  ./run.sh     (stop with ./stop.sh)"
