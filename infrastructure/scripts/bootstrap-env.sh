#!/usr/bin/env bash
# Creates .env from .env.example and fills blank secrets with random values. Never overwrites a value you set.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f .env ] || cp .env.example .env
gen() { python3 -c 'import secrets;print(secrets.token_urlsafe(36))'; }
for k in POSTGRES_PASSWORD JWT_SECRET ERP_ADMIN_TOKEN ERP_CALLBACK_SECRET; do
  if grep -Eq "^$k=\s*$" .env; then
    v="$(gen)"; python3 - "$k" "$v" <<'PY'
import sys,re,pathlib
k,v=sys.argv[1:]; p=pathlib.Path(".env"); s=p.read_text()
p.write_text(re.sub(rf"^{k}=\s*$", f"{k}={v}", s, flags=re.M))
PY
    echo "generated $k"
  fi
done
chmod 600 .env; echo ".env ready (git-ignored)."
