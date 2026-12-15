#!/usr/bin/env bash
# Serve the front door for a real Sim Hours run, from this repository.
#   scripts/serve.sh            (PORT defaults to 8080; the front door is at http://127.0.0.1:$PORT/mcp)
# Keeps the machine from sleeping while it runs (a build takes one to two hours), appends its output to
# var/frontdoor.log, and writes the graded records (ledger/, conversations/, deliveries/, releases/) at the
# repository root. If it stops, start it again: live versions restart and unfinished orders resume.
set -u
cd "$(dirname "$0")/.."
secret=$(grep -E '^HARNESS_SECRET=' .env 2>/dev/null | cut -d= -f2-)
if [ -z "$secret" ] || [ "$secret" = "local-dev-secret" ]; then
  echo "Put the registration secret Sim Hours gave you in .env as HARNESS_SECRET=... first." >&2
  exit 1
fi
mkdir -p var
echo "--- $(date -u +%FT%TZ) front door starting on port ${PORT:-8080}" >> var/frontdoor.log
systemd-inhibit --what=sleep:idle --who=delivery-harness --why="serving a Sim Hours run" \
  .venv/bin/python -m harness.frontdoor 2>&1 | tee -a var/frontdoor.log
