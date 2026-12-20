#!/bin/sh
set -eu

mkdir -p /app/data/indexes

if [ "${SEED_DEMO:-false}" = "true" ]; then
  echo "SEED_DEMO=true: running idempotent demo seed..."
  python -m backend.scripts.seed --demo
fi

# --proxy-headers trusts proxy forwarding headers from loopback by default
# without blindly trusting arbitrary X-Forwarded-For values (--forwarded-allow-ips="*").
exec uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers
