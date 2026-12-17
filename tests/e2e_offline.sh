#!/usr/bin/env bash
# The whole path offline: stub model + local stand-in for Sim Hours + the real harness. Usage: tests/e2e_offline.sh [--contract-check]
set -u
cd "$(dirname "$0")/.."
export HARNESS_WORK="${HARNESS_WORK:-$(mktemp -d)}"
export HARNESS_RECORDS="$HARNESS_WORK/records" HARNESS_SECRET=local-dev-secret
mkdir -p "$HARNESS_WORK"
export PORT="${PORT:-8080}" STUB_PORT="${STUB_PORT:-9200}"
export MODEL_PROVIDER=gateway SIMHOURS_MODEL_OPENAI_BASE_URL="http://127.0.0.1:$STUB_PORT/v1" SIMHOURS_MODEL_API_KEY=stub
.venv/bin/python tests/stub_model.py "$STUB_PORT" & STUB=$!
.venv/bin/python -m harness.frontdoor > "$HARNESS_WORK/frontdoor.log" 2>&1 & FD=$!
# stop only what this script started: the stub, the front door and the apps the front door started
trap 'pkill -P $FD 2>/dev/null; kill $STUB $FD 2>/dev/null; sleep 4; kill -9 $FD 2>/dev/null' EXIT INT TERM
sleep 3
uv run python -m fakeworld.run --frontdoor "http://127.0.0.1:$PORT/mcp" --secret "$HARNESS_SECRET" --fast --out "$HARNESS_WORK/debrief.json" "$@"
echo "exit=$? work=$HARNESS_WORK"
