"""Development tool: run only discovery (the interview and the mold) against the local stand-in, with real models.

    uv run python scripts/discovery_trial.py <out dir> [--runs N]

For each run it starts a fresh stand-in world, interviews its people exactly as an order would, writes the mold, and
prints which of the stand-in's rules (R1-R12) the mold holds. The conversation and mold of each run are written to
<out dir>/run<i>/. Used to measure changes to the interview without building and gating a whole product."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fakeworld.run import Admin
from fakeworld.scenario import REQUEST_TEXT
from fakeworld.server import start_in_thread
from fakeworld.world import World
from harness import config, stages
from harness.kit.mcpx import Remote
from harness.llm import Models
from harness.store import StageRun, Store

RULES = [f"R{i}" for i in range(1, 13)]


async def one(i: int, out: Path) -> dict:
    home = out / f"run{i}"
    home.mkdir(parents=True, exist_ok=True)
    config.RECORDS = home
    srv, base = start_in_thread(World("factory-t", "app-t", "admin-t"))
    order_id = f"discovery-{i}"
    Admin(base, "admin-t").do("begin_order", order_id=order_id)
    store = Store(home / "trial.db")
    order = {"order_id": order_id, "run_id": f"trial-{i}", "product_id": "halden-trail", "client_name": "Halden Trail",
             "request_text": REQUEST_TEXT, "kind": "new_product"}
    store.put("orders", order_id=order_id, run_id=order["run_id"], kind="new_product", product_id="halden-trail", body={}, state="", created=0)
    cfg = config.routes()
    models = Models(cfg, store)
    world = Remote(f"{base}/mcp", "factory-t")
    run = StageRun(id=f"d{i}", product_id="halden-trail", order_id=order_id, run_id=order["run_id"], stage="analyse", harness="native", model="")
    t0 = time.monotonic()
    found = await stages.interview(models, store, order, run, world, max_questions=int(cfg["limits"]["max_questions"]),
                                   sweep=int(cfg["limits"].get("sweep_questions", 0)))
    mold = await stages.write_mold(models, order, run, found, "v1")
    await world.close()
    srv.should_exit = True
    (home / "mold.yaml").write_text(stages.dump(mold))
    ids = [r.get("id") for r in mold.get("rules") or []]
    res = {"run": i, "rules": [r for r in RULES if r in ids], "missing": [r for r in RULES if r not in ids],
           "questions": len(found["qa"]), "sweep": sum(1 for x in found["qa"] if x["round"] == "sweep"),
           "defaults": len(mold.get("defaults") or []), "minutes": round((time.monotonic() - t0) / 60, 1),
           "tokens_in": run.tokens_in, "tokens_out": run.tokens_out}
    (home / "result.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res), flush=True)
    return res


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--runs", type=int, default=1)
    a = ap.parse_args()
    config.load_env()
    for i in range(1, a.runs + 1):          # one after another: each run sets config.RECORDS for its own logs
        await one(i, a.out)


if __name__ == "__main__":
    asyncio.run(main())
