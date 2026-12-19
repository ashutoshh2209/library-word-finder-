#!/bin/sh
set -eu

mkdir -p /app/data/indexes

if [ "${SEED_DEMO:-false}" = "true" ]; then
  echo "SEED_DEMO=true: running idempotent demo seed..."
  python -m backend.scripts.seed --demo
fi

exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
