#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
APP="$ROOT/stage4_app/tools/Postgres.app"
if [[ ! -d "$APP" ]]; then APP="/Applications/Postgres.app"; fi
PG_BIN=""
for candidate in "$APP/Contents/Versions/latest/bin" "$APP/Contents/Versions/18/bin" "$APP/Contents/Versions/17/bin"; do
  if [[ -x "$candidate/pg_ctl" ]]; then PG_BIN="$candidate"; break; fi
done
if [[ -z "$PG_BIN" ]]; then echo "Postgres.app not found."; exit 1; fi
"$PG_BIN/pg_ctl" -D "$ROOT/stage4_app/postgres-data" stop
