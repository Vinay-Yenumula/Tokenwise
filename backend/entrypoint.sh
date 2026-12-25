#!/bin/sh
set -eu

# Postgres may accept connections a moment after the Compose healthcheck passes.
i=0
until alembic upgrade head; do
  i=$((i + 1))
  if [ "$i" -ge 30 ]; then
    echo "database migrations failed after ${i} attempts" >&2
    exit 1
  fi
  echo "waiting for database (${i}/30)..."
  sleep 2
done

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
