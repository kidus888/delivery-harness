"""Development tool: ask several models for the same examiner task and count the checks the gate would accept.

    uv run python scripts/examiner_trial.py <mold.yaml> <rule id> <out dir> <model id> [<model id> ...]

Each model gets the harness's own EXAMINE prompt for one rule and is asked for 3 checks. For each model it prints the
time taken, how the call ended, how many checks came back, how many pass `valid_check`, and how many assert an
idempotency key (which an app may choose freely, so a check that asserts one is wrong). The raw answer and the valid
checks are written to <out dir>/trial-<model>.txt and .json. Models are called on NVIDIA's API (NVIDIA_API_KEY), or on Groq's with a groq: prefix (GROQ_API_KEY).
Used for the routing decision for the examine stage: see config/routing-changes.yaml and evidence/examiner-trial/."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml

from harness import config
from harness.kit import parse_json
from harness.llm import stream_chat
from harness.stages import EXAMINE, dump, valid_check


async def one(model_id: str, user: str, tools: list[dict], rule_ids: list[str], out: Path) -> None:
    t = time.time()
    model_id, _, effort = model_id.partition("@")                  # e.g. groq:openai/gpt-oss-120b@medium
    provider, _, model_id = model_id.rpartition(":") if model_id.startswith("groq:") else ("nvidia", "", model_id)
    name = model_id.split("/")[-1]
    m = {"id": model_id, "base_url": "https://integrate.api.nvidia.com/v1", "key": os.environ["NVIDIA_API_KEY"],
         "params": {"reasoning_effort": "low"} if "mistral" in model_id else {}}
    if provider == "groq":
        m.update(base_url="https://api.groq.com/openai/v1", key=os.environ["GROQ_API_KEY"],
                 params={"reasoning_effort": effort or "low"} if "gpt-oss" in model_id else {})
    name += f"-{effort}" if effort else ""
    try:
        text, usage, finish = await stream_chat(m, EXAMINE, user, 12000, 0.2)
        (out / f"trial-{name}.txt").write_text(text)
        got = parse_json(text)
        checks = got if isinstance(got, list) else got.get("checks", [])
        ok = [c for c in checks if valid_check(c, tools, rule_ids)]
        idem = sum("idempotency_key" in json.dumps(c.get("steps")) for c in ok)
        (out / f"trial-{name}.json").write_text(json.dumps(ok, indent=1))
        print(f"{model_id}: {time.time() - t:.0f} s, finish={finish}, {len(checks)} checks, {len(ok)} valid, "
              f"{idem} assert idempotency keys, out tokens {usage.get('completion_tokens')}")
    except Exception as e:
        print(f"{model_id}: {time.time() - t:.0f} s ERROR {type(e).__name__}: {str(e)[:150]}")


async def main() -> None:
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    mold_path, rule, out, models = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4:]
    config.load_env()
    out.mkdir(parents=True, exist_ok=True)
    mold = yaml.safe_load(mold_path.read_text())
    slim = {k: v for k, v in mold.items() if k not in ("services", "request")}
    tools = mold["services"]
    group = [r for r in mold["rules"] if r["id"] == rule]
    base = (f"MOLD:\n{dump(slim)}\n\nTOOLS (writes take idempotency_key, which you leave out):\n"
            + "\n".join(f"- {t['tool']} [{'write' if t['writes'] else 'read'}] args={json.dumps((t['input_schema'] or {}).get('properties') or {})[:400]} : {t['description'][:240]}" for t in tools))
    user = base + f"\n\nWrite 3 checks for this rule: {json.dumps(group)}\nPrefix check ids with B1-."
    rule_ids = [r["id"] for r in mold["rules"]]
    await asyncio.gather(*(one(m, user, tools, rule_ids, out) for m in models))


if __name__ == "__main__":
    asyncio.run(main())
