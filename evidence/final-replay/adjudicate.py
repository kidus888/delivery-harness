"""Replay the adjudication prompt on the Final's checks that the app kept failing (no run records are written).

    uv run python evidence/final-replay/adjudicate.py C24 C25 ... > evidence/final-replay/adjudication.txt
Needs the Final's mold and checks in var/ (var/products/larkspur-pantry-c6d4cb, var/examiner/larkspur-pantry-c6d4cb)."""
import asyncio, json, subprocess, sys, tempfile, yaml
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from harness import config, stages
from harness.orders import ADJUDICATE, world_numbers
from harness.llm import Models
from harness.store import StageRun, Store

async def main():
    config.load_env()
    out = Path(tempfile.mkdtemp())
    config.WORK = out
    store = Store(out / "adj.db")
    store.put("orders", order_id="adj", run_id="adj", kind="new_product", product_id="p", body={}, state="", created=0)
    models = Models(config.routes(), store)
    W = ROOT / "var"
    mold = yaml.safe_load(subprocess.run(["git", "-C", str(W / "products/larkspur-pantry-c6d4cb/repo"), "show", "ad6fa54:mold.yaml"],
                                         capture_output=True, text=True, check=True).stdout)   # v1's mold (the release v1 was built under)
    cs = json.loads((W / "examiner/larkspur-pantry-c6d4cb/checks-v1.json").read_text())
    cs = {c["id"]: c for c in (cs if isinstance(cs, list) else cs["checks"])}
    slim = stages.dump({k: v for k, v in mold.items() if k not in ("services", "samples", "request")})
    duties = "\n".join(f"- {d['id']}: {d['text']}" for d in stages.CROSS)
    order = {"order_id": "adj", "run_id": "adj", "product_id": "p"}
    sr = StageRun(id="a", product_id="p", order_id="adj", run_id="adj", stage="examine", harness="examiner", model="")
    ids = sys.argv[1:]
    async def one(cid):
        c = {k: v for k, v in cs[cid].items() if k not in ("adjudicated", "quarantined")}
        try:
            v = await models.chat_json("examine", order, sr, ADJUDICATE, f"MOLD:\n{slim}\n\nDUTIES:\n{duties}\n\nCHECK:\n{json.dumps(c, indent=1)}"
                f"\n\nNUMBERS IN THE CHECK'S WORLD: {world_numbers(c)}\n\nCALENDAR:\n{stages.calendar_for(json.dumps(c), 8)}", max_tokens=5000)
        except Exception as e:
            v = {"error": str(e)[:200]}
        return cid, v
    for cid, v in await asyncio.gather(*(one(i) for i in ids)):
        print(cid, "correct" if v.get("check_is_correct") else ("WRONG" if v.get("check_is_correct") is False else v), "|", str(v.get("why", ""))[:220], flush=True)
asyncio.run(main())
