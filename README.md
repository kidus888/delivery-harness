# delivery-harness

TRP2 Week 2. A delivery harness: it takes a client's order through an MCP front door (Factory contract v1),
interviews the client's people, writes a mold, has a builder write the app, gates it with checks the builder
cannot read, deploys it, carries its live traffic, and ships change orders beside the live version.

Status (2026-12-17): the harness has run in Sim Hours four times: the Factory contract check and three Halden Trail
runs (scores 57, 59, 59). In each Halden run every delivery was answered in time with no unsafe money and nothing
repeated, but the gate refused the built app and the harness's safe fallback served the shift. What it cost and how
long it took: `RESULTS.md`; every release: `RELEASES.md`; what is claimed and what is not yet true: `CLAIMS.md`.
Offline, the whole path also runs against a local stand-in for Sim Hours (`fakeworld/`) with a scripted model, and
the Docker image runs it with only the Final's `SIMHOURS_*` variables.

For a Sim Hours run: put the registration secret in `.env` as `HARNESS_SECRET` (`scripts/set_secret.sh` asks for it
without showing it; `scripts/set_secret.sh NVIDIA_API_KEY` does the same for a model key), start `scripts/serve.sh`, expose
port 8080 at an https address (for example `sudo tailscale funnel --bg 8080`), register `https://<address>/mcp` in
Sim Hours as a Harness (Factory contract v1), then run `uv run python scripts/report.py` after the run.

## Layout

| Path | What it is |
| --- | --- |
| `harness/frontdoor.py` | The front door: `describe`, `submit_order`, `order_status`, `deliver`; signature check; request-id idempotency |
| `harness/orders.py` | The stage loop for a new product and for a change order; gate rounds; release; change-over |
| `harness/stages.py` | Model-driven stages: interview, mold, plan, examiner's checks, the `mini` builder |
| `harness/gate.py` | Hidden checks, a mock of the client's services per check, the verdict builders may see, planted-bug runs |
| `harness/deploy.py` | Runs each released version as a process; live pointer; blue-green switch with drain |
| `harness/kit/` | The chassis copied into every product: exactly-once actions, retries, approval guard, model reads |
| `harness/repo.py` | A git repository and issues per product, committed under the harness's identity |
| `harness/store.py`, `harness/llm.py` | Records and ledger; metered model calls, budget and kill switch |
| `config/routes.yaml` | Which harness and model runs each stage, and the limits |
| `fakeworld/` | A local stand-in for Sim Hours (Halden Trail). A guess built from the brief; see its README |
| `tests/` | Unit tests; `stub_model.py` and `fixtures/` are test-only (a scripted model and a hand-written refund desk) |
| `scripts/` | `report.py` (RELEASES.md, RESULTS.md); development tools `rebuild.py` (repeat build and gate for an earlier run) and `examiner_trial.py` (compare models on the examiner's task) |
| `evidence/` | Measurements behind routing changes and claims (see its README) |
| `RESULTS.md`, `RELEASES.md` | Cost and time per stage, order and delivery, the routing changes, and every release; written by `scripts/report.py` from the records |
| `checks/` | The examiner's checks and every gate round, published after the runs (builders never see them) |

Records are written as files: `ledger/`, `conversations/`, `deliveries/`, `releases/` (under `HARNESS_RECORDS`,
by default the repository root). Checks and gate records live in `var/examiner/<product>/`, outside every product
repository and working tree.

## Run

```sh
uv sync
# .env: HARNESS_SECRET=<Sim Hours registration secret> and a model key, e.g. NVIDIA_API_KEY=...
uv run python -m harness.frontdoor                  # the front door on :8080/mcp

uv run pytest -q                                    # unit tests + the stand-in's tests
tests/e2e_offline.sh --contract-check               # contract check, offline
tests/e2e_offline.sh                                # a whole run offline with the scripted model
tests/e2e_restart.sh                                # the offline run, with the front door killed mid-build and restarted
tests/e2e_real.sh                                   # a whole run with real models against the local stand-in
docker build --platform linux/amd64 -t delivery-harness:dev .
tests/e2e_container.sh                              # the offline run against the image, with only SIMHOURS_* set; every
                                                    # release commit must reach the git remote (BUDGET=0.05 tests a budget stop)
uv run python scripts/report.py                     # RELEASES.md and RESULTS.md from ledger/, deliveries/, releases/

# against the stand-in with real models (needs a model key in .env):
uv run python -m fakeworld.run --frontdoor http://127.0.0.1:8080/mcp --secret "$HARNESS_SECRET" --fast
```

Environment: `HARNESS_SECRET`, `PORT`, `HARNESS_WORK` (default `var/`). Product repositories: a GitHub App
(`HARNESS_GH_APP_ID`, `HARNESS_GH_APP_KEY` = path to its private key, `HARNESS_GH_OWNER` = the organisation it is
installed on), or `HARNESS_GH_TOKEN` + `HARNESS_GH_OWNER`, or `HARNESS_GIT_REMOTE`; with none of them a local bare
repository is used. `MODEL_ID_LARGE` / `MODEL_ID_SMALL` and `ROUTE_MODEL_<STAGE>` to override `config/routes.yaml`. In the
sandbox the `SIMHOURS_*` variables are read directly. Kill switch: create `var/KILL`.

## Registered harnesses and models

- `native` (interview, mold, plan), `examiner` (checks), `mini` (the in-house builder: the whole file from the
  mold, then search/replace edits from the gate's verdict), `gate` (runs checks; no model), `kit` (the live app's reading of customer text).
- Models (NVIDIA's free API, `NVIDIA_API_KEY`): Nemotron 3 Ultra (analyse, implement, fix rounds with thinking off,
  and the examiner since NVIDIA retired Mistral Large 4 on 2026-12-15), Laguna XS 2.1 (plan, the live app's reading of
  customer text). Backups when Ultra stops answering: Nemotron 3.5 Super (thinking off), Ultra paid on OpenRouter
  (`OPENROUTER_PAID_API_KEY`), the free Ultra and Super on OpenRouter (`OPENROUTER_API_KEY`), then Kimi K3.1 Pro. Why each:
  `config/routes.yaml`, `config/routing-changes.yaml` and `DESIGN.md`. In the Sim Hours sandbox every route goes to
  the metered service Sim Hours provides, picked by the preferences in `config/routes.yaml`.

## Known gaps

Listed in `CLAIMS.md`, with the files behind each claim.

## Credit

Everything in this repository was written for this assignment. Libraries: the MCP Python SDK, Starlette, uvicorn,
httpx2, PyYAML, PyJWT. Specification: Standard Webhooks (standardwebhooks.com), whose signature scheme Sim Hours uses; `tests/test_harness.py::test_signature_check` uses the specification's published example key and message, which is why secret scanners flag that file. Ideas: holdout checks (McCarthy 2026), mutation testing (DeMillo et al. 1978), blue-green
release (Fowler 2010), the idempotency key (IETF draft), as cited in the Week 2 brief.
