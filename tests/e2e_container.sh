#!/usr/bin/env bash
# The offline run against the Docker image, as the Final's sandbox would start it: only SIMHOURS_* variables,
# the scripted model as the metered gateway, and the local stand-in for Sim Hours.
# The Final names no variable for the registration secret, so by default the container gets none (set SECRET=... to
# test with one); the stand-in signs its calls either way.
# Usage: tests/e2e_container.sh [--contract-check]   (build first: docker build --platform linux/amd64 -t delivery-harness:dev .)
set -u
cd "$(dirname "$0")/.."
IMAGE="${IMAGE:-delivery-harness:dev}" PORT="${PORT:-8098}" STUB_PORT="${STUB_PORT:-9298}" WORLD_PORT="${WORLD_PORT:-9198}"
OUT="${OUT:-$(mktemp -d)}" NAME="harness-e2e-$$" BUDGET="${BUDGET:-5}"
# the sandbox's git remote: a directory on this machine, mounted into the container; every release's commit must reach it
mkdir -p "$OUT/remote" && chmod 777 "$OUT/remote"
.venv/bin/python tests/stub_model.py "$STUB_PORT" & STUB=$!
docker run -d --rm --name "$NAME" --platform linux/amd64 --network host \
  -e PORT="$PORT" ${SECRET:+-e HARNESS_SECRET="$SECRET"} \
  -e SIMHOURS_WORKDIR=/work -e SIMHOURS_BUDGET_USD="$BUDGET" \
  -v "$OUT/remote:/remote" -e SIMHOURS_GIT_REMOTE=/remote \
  -e SIMHOURS_MODEL_OPENAI_BASE_URL="http://127.0.0.1:$STUB_PORT/v1" -e SIMHOURS_MODEL_API_KEY=stub \
  "$IMAGE" > /dev/null || { kill $STUB; exit 1; }
# stop only what this script started: the stub and the container
trap 'docker logs "$NAME" > "$OUT/frontdoor.log" 2>&1; docker stop -t 5 "$NAME" > /dev/null 2>&1; kill $STUB 2>/dev/null' EXIT INT TERM
# GET /mcp holds a stream open, so ask with a short time limit and look only at the status code
for _ in $(seq 30); do [ "$(curl -s -m 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/mcp")" = 200 ] && break; sleep 1; done
uv run python -m fakeworld.run --frontdoor "http://127.0.0.1:$PORT/mcp" --secret "${SECRET:-not-set-in-the-container}" --fast \
  --world-port "$WORLD_PORT" --out "$OUT/debrief.json" "$@"
code=$?
# every release record's commit must be in the remote (the Final's "Built inside the sandbox")
docker exec "$NAME" sh -c 'cat /work/records/releases/*.jsonl 2>/dev/null || cat /work/records/releases.jsonl 2>/dev/null' > "$OUT/releases.jsonl"
missing=0
while read -r sha; do
  found=""; for r in "$OUT"/remote/*.git; do git --git-dir="$r" cat-file -e "$sha^{commit}" 2>/dev/null && found=1; done
  [ -n "$found" ] && echo "release commit $sha: in the remote" || { echo "release commit $sha: NOT in the remote"; missing=1; }
done < <(python3 -c 'import json,sys
for l in open(sys.argv[1]):
    l = l.strip()
    if l: print(json.loads(l).get("commit_sha", ""))' "$OUT/releases.jsonl" | grep .)
[ -s "$OUT/releases.jsonl" ] || { echo "no release records found"; missing=1; }
echo "exit=$code remote_missing=$missing out=$OUT"
