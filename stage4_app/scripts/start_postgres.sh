#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP="$ROOT/stage4_app/tools/Postgres.app"
if [[ ! -d "$APP" ]]; then APP="/Applications/Postgres.app"; fi
if [[ ! -d "$APP" ]]; then
  echo "Postgres.app not found. Install it in /Applications or place it in stage4_app/tools/Postgres.app."
  exit 1
fi
PG_BIN=""
for candidate in "$APP/Contents/Versions/latest/bin" "$APP/Contents/Versions/18/bin" "$APP/Contents/Versions/17/bin"; do
  if [[ -x "$candidate/pg_ctl" ]]; then PG_BIN="$candidate"; break; fi
done
if [[ -z "$PG_BIN" ]]; then
  echo "Could not find PostgreSQL command-line tools inside $APP"
  exit 1
fi
DATA="$ROOT/stage4_app/postgres-data"
mkdir -p "$ROOT/stage4_app"
if [[ ! -f "$DATA/PG_VERSION" ]]; then
  "$PG_BIN/initdb" -D "$DATA" --auth-local=trust --auth-host=trust --encoding=UTF8 --locale=C
fi
if ! "$PG_BIN/psql" -h 127.0.0.1 -p 5432 -d postgres -tAc "SELECT 1" >/dev/null 2>&1; then
  "$PG_BIN/pg_ctl" -D "$DATA" -o "-h 127.0.0.1 -p 5432" -l "$ROOT/stage4_app/postgres.log" start
fi
if ! "$PG_BIN/psql" -h 127.0.0.1 -p 5432 -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='industrialai'" | grep -q 1; then
  "$PG_BIN/createdb" -h 127.0.0.1 -p 5432 industrialai
fi
echo "IndustrialAI PostgreSQL is ready at 127.0.0.1:5432/industrialai"
