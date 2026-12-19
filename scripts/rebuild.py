"""Development tool: repeat only build -> gate -> fix for a product an earlier run already discovered and examined.

    uv run python scripts/rebuild.py <work dir of a run> [--rounds 4] [--out DIR]
    uv run python scripts/rebuild.py <work dir of a run> --regate handlers.py [...]   (gate saved code again, no model calls)
    uv run python scripts/rebuild.py <work dir of a run> --start handlers.py         (fix rounds from saved code)
    add --conform to make the checks' data the types the client's systems use first

Reuses that run's mold and hidden checks; writes the new code and the gate records to --out (never into the
run's own records). Not used by the harness itself."""
from __future__ import annotations

import argparse
import asyncio
import glob
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml

from harness.orders import Factory
from harness import config, gate, stages
from harness.llm import Models
from harness.store import StageRun, Store


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--version", default="v1")
    ap.add_argument("--out", type=Path, default=Path("/tmp/rebuild"))
    ap.add_argument("--regate", type=Path, nargs="*", help="handlers files to gate again with the current judge; no building")
    ap.add_argument("--conform", action="store_true", help="first make the checks' data the types their systems use (stages.conform_fixtures)")
    ap.add_argument("--examine", action="store_true", help="write fresh checks from the mold first (with reference records), instead of the run's own")
    ap.add_argument("--start", type=Path, help="begin from this handlers file (fix rounds only) instead of building from the mold")
    a = ap.parse_args()
    config.load_env()
    src = Path(glob.glob(f"{a.work}/products/*/repo")[0])
    tree = a.out / "repo"
    shutil.rmtree(a.out, ignore_errors=True)
    shutil.copytree(src, tree, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    mold = yaml.safe_load((tree / "mold.yaml").read_text())
    pid = src.parent.name
    found = glob.glob(f"{a.work}/examiner/{pid}/checks-{a.version}.json")
    checks = json.loads(Path(found[0]).read_text()) if found else []
    config.WORK = a.out
    store = Store(a.out / "rebuild.db")
    order = {"order_id": "rebuild", "run_id": "rebuild", "product_id": pid, "client_name": mold.get("client", ""), "request_text": mold.get("request", "")}
    store.put("orders", order_id="rebuild", run_id="rebuild", kind="new_product", product_id=pid, body={}, state="", created=0)
    models = Models(config.routes(), store)
    if a.examine:
        er = StageRun(id="ex", product_id=pid, order_id="rebuild", run_id="rebuild", stage="examine", harness="examiner", model="")
        checks = await stages.examine(models, order, er, mold, store_dir=gate.store_dir(pid))
        print(f"examined: {len(checks)} checks; {er.note}", flush=True)
    gate.save_checks(pid, a.version, checks)
    ref_file = gate.store_dir(pid) / "reference.json"
    run_ref = Path(f"{a.work}/examiner/{pid}/reference.json")
    if not ref_file.exists() and run_ref.exists():         # the run's own reference records, as its builder saw them
        shutil.copy(run_ref, ref_file)
    reference = json.loads(ref_file.read_text()) if ref_file.exists() else None
    print(f"builder sees reference records: {bool(reference)}", flush=True)
    tools = [{"name": s["tool"], "description": s.get("description", ""), "input_schema": s.get("input_schema")} for s in mold["services"]]
    g = mold.get("guiderails") or {}
    guard = Factory._guard(mold)
    llm = models.model("intake")
    if a.conform:
        dropped: list[dict] = []
        er = StageRun(id="cf", product_id=pid, order_id="rebuild", run_id="rebuild", stage="examine", harness="examiner", model="")
        ref = json.loads(ref_file.read_text()) if ref_file.exists() else {}
        checks = await stages.conform_fixtures(models, order, er, "examine", checks, mold, dropped,
                                               reference=[{"tool": t, "result": r} for t, r in (ref.get("records") or {}).items()])
        gate.save_checks(pid, a.version, checks)
        (a.out / "conform-dropped.json").write_text(json.dumps(dropped, indent=1))
        print(f"conformed: {len(checks)} checks kept; dropped: {[d['check'] for d in dropped]}", flush=True)
    if a.regate:
        for f in a.regate:
            (tree / "app" / "handlers.py").write_text(f.read_text())
            rec = await gate.run_gate(pid, a.version, tree, tools, guard, llm, repeats=3)
            (a.out / f"regate-{f.stem}.json").write_text(json.dumps(rec, indent=1))
            bad = [f"{r['id']} {','.join(r['fails'])} | {'; '.join(r['answers'])[:140]}" for r in rec["results"] if not r["passed"]]
            print(f"{f.name}: {rec['passed']}/{rec['checks']} pass", *bad, sep="\n  ", flush=True)
        return
    issues = [{"number": 1, "title": "Build the app from the mold", "body": "Every rule in the mold is applied."}]
    run = StageRun(id="rb", product_id=pid, order_id="rebuild", run_id="rebuild", stage="implement", harness="mini", model="")
    code = a.start.read_text() if a.start else await stages.implement(models, order, run, mold, issues, reference=reference)
    for rnd in range(1, a.rounds + 2):
        (tree / "app" / "handlers.py").write_text(code)
        (a.out / f"handlers-round{rnd}.py").write_text(code)
        rec = await gate.run_gate(pid, a.version, tree, tools, guard, llm, repeats=3)
        (a.out / f"gate-round{rnd}.json").write_text(json.dumps(rec, indent=1))
        print(f"round {rnd}: {rec['passed']}/{rec['checks']} pass; builder tokens so far {run.tokens_in} in, {run.tokens_out} out", flush=True)
        if rec["passed"] == rec["checks"] or rnd > a.rounds:
            break
        code = await stages.implement(models, order, run, mold, issues, current=code, verdict=gate.verdict_for_builder(rec), reference=reference)


if __name__ == "__main__":
    asyncio.run(main())
