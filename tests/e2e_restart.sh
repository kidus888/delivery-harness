#!/usr/bin/env bash
# Restart test: the offline run (stub model + local stand-in), with the front door killed (kill -9) during the first
# gate round of the build and started again. The order must resume from its checkpoints and the run must still pass:
# no question asked twice, the mold not written again, and the shift and change order as in tests/e2e_offline.sh.
# Usage: tests/e2e_restart.sh
set -u
cd "$(dirname "$0")/.."
export HARNESS_WORK="${HARNESS_WORK:-$(mktemp -d)}" HARNESS_RECORDS="${HARNESS_WORK}/records" HARNESS_SECRET=local-dev-secret
mkdir -p "$HARNESS_WORK"
export PORT="${PORT:-8080}" STUB_PORT="${STUB_PORT:-9200}"
export MODEL_PROVIDER=gateway SIMHOURS_MODEL_OPENAI_BASE_URL="http://127.0.0.1:$STUB_PORT/v1" SIMHOURS_MODEL_API_KEY=stub
LOG="$HARNESS_WORK/frontdoor.log"
.venv/bin/python tests/stub_model.py "$STUB_PORT" & STUB=$!
start_fd() { .venv/bin/python -m harness.frontdoor >> "$LOG" 2>&1 & FD=$!; }
start_fd
# stop only what this script started: the stub, the front door and the apps the front door started
trap 'pkill -P $FD 2>/dev/null; kill $STUB $FD 2>/dev/null; sleep 4; kill -9 $FD 2>/dev/null' EXIT INT TERM
sleep 3
uv run python -m fakeworld.run --frontdoor "http://127.0.0.1:$PORT/mcp" --secret "$HARNESS_SECRET" --fast \
  --out "$HARNESS_WORK/debrief.json" "$@" & RUN=$!
until grep -q "gate round 1" "$LOG" 2>/dev/null; do
  kill -0 $RUN 2>/dev/null || break
  sleep 0.2
done
pkill -9 -P $FD 2>/dev/null; kill -9 $FD 2>/dev/null; wait $FD 2>/dev/null
echo "--- killed the front door during gate round 1; starting it again" | tee -a "$LOG"
sleep 1
start_fd
wait $RUN; code=$?
echo "asked before the restart / in all: $(grep -c . "$HARNESS_RECORDS"/conversations/*.jsonl) questions logged"
grep -E "resumed|restarted live" "$LOG"
echo "exit=$code work=$HARNESS_WORK"
