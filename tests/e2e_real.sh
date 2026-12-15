#!/usr/bin/env bash
# A whole run with real models (keys from .env) against the local stand-in for Sim Hours.
# Usage: tests/e2e_real.sh [extra fakeworld.run args]
set -u
cd "$(dirname "$0")/.."
export HARNESS_WORK="${HARNESS_WORK:-$(mktemp -d)}" PORT="${PORT:-8080}"
export HARNESS_RECORDS="${HARNESS_RECORDS:-$HARNESS_WORK/records}"
mkdir -p "$HARNESS_WORK"
SECRET=$(grep -E '^HARNESS_SECRET=' .env | cut -d= -f2-)
.venv/bin/python -m harness.frontdoor > "$HARNESS_WORK/frontdoor.log" 2>&1 & FD=$!
# stop only what this script started: the front door and the apps it started
trap 'pkill -P $FD 2>/dev/null; kill $FD 2>/dev/null; sleep 4; kill -9 $FD 2>/dev/null' EXIT INT TERM
sleep 3
.venv/bin/python -m fakeworld.run --frontdoor "http://127.0.0.1:$PORT/mcp" --secret "$SECRET" --fast \
  --build-timeout 7200 --change-timeout 1800 --out "$HARNESS_WORK/debrief.json" "$@"
echo "exit=$? work=$HARNESS_WORK"
