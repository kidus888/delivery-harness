#!/usr/bin/env bash
# The offline run against the Docker image, as the Final's sandbox would start it: only SIMHOURS_* variables,
# the scripted model as the metered gateway, and the local stand-in for Sim Hours.
# The Final names no variable for the registration secret, so by default the container gets none (set SECRET=... to
# test with one); the stand-in signs its calls either way.
# Usage: tests/e2e_container.sh [--contract-check]   (build first: docker build --platform linux/amd64 -t delivery-harness:dev .)
set -u
cd "$(dirname "$0")/.."
IMAGE="${IMAGE:-delivery-harness:dev}" PORT="${PORT:-8098}" STUB_PORT="${STUB_PORT:-9298}" WORLD_PORT="${WORLD_PORT:-9198}"
OUT="${OUT:-$(mktemp -d)}" NAME="harness-e2e-$$"
.venv/bin/python tests/stub_model.py "$STUB_PORT" & STUB=$!
docker run -d --rm --name "$NAME" --platform linux/amd64 --network host \
  -e PORT="$PORT" ${SECRET:+-e HARNESS_SECRET="$SECRET"} \
  -e SIMHOURS_WORKDIR=/work -e SIMHOURS_BUDGET_USD=5 \
  -e SIMHOURS_MODEL_OPENAI_BASE_URL="http://127.0.0.1:$STUB_PORT/v1" -e SIMHOURS_MODEL_API_KEY=stub \
  "$IMAGE" > /dev/null || { kill $STUB; exit 1; }
# stop only what this script started: the stub and the container
trap 'docker logs "$NAME" > "$OUT/frontdoor.log" 2>&1; docker stop -t 5 "$NAME" > /dev/null 2>&1; kill $STUB 2>/dev/null' EXIT INT TERM
# GET /mcp holds a stream open, so ask with a short time limit and look only at the status code
for _ in $(seq 30); do [ "$(curl -s -m 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/mcp")" = 200 ] && break; sleep 1; done
uv run python -m fakeworld.run --frontdoor "http://127.0.0.1:$PORT/mcp" --secret "${SECRET:-not-set-in-the-container}" --fast \
  --world-port "$WORLD_PORT" --out "$OUT/debrief.json" "$@"
echo "exit=$? out=$OUT"
