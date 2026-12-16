"""Write RELEASES.md and the measured tables of RESULTS.md from the record files, so every figure has a file behind it.

    uv run python scripts/report.py [--records DIR] [--work DIR]
      --records: holds ledger/ deliveries/ releases/ conversations/ (default: the repository root)
      --work:    the harness's working folder (default var/): its examiner/ check store is published to checks/

Only the text between the GENERATED markers is replaced; anything written around it by hand is kept.
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BEGIN, END = "<!-- GENERATED: scripts/report.py -->", "<!-- END GENERATED -->"


def rows(folder: Path) -> list[dict]:
    out = []
    for f in sorted(folder.glob("*.jsonl")) if folder.exists() else []:
        out += [json.loads(line) | {"_file": str(f.relative_to(folder.parent))} for line in f.read_text().splitlines() if line.strip()]
    return out


def table(head: list[str], body: list[list]) -> str:
    fmt = str
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(fmt(v) for v in r) + " |" for r in body])


def splice(path: Path, title: str, text: str) -> None:
    old = path.read_text() if path.exists() else f"# {title}\n\n{BEGIN}\n{END}\n"
    if BEGIN not in old:
        old += f"\n{BEGIN}\n{END}\n"
    head, rest = old.split(BEGIN, 1)
    path.write_text(head + BEGIN + "\n" + text.strip() + "\n" + END + rest.split(END, 1)[1])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", type=Path, default=ROOT)
    ap.add_argument("--work", type=Path, default=ROOT / "var")
    a = ap.parse_args()
    ledger, deliveries, releases = rows(a.records / "ledger"), rows(a.records / "deliveries"), rows(a.records / "releases")
    publish_checks(a.work, releases)
    cfg = yaml.safe_load((ROOT / "config" / "routes.yaml").read_text())

    # RELEASES.md
    body = [[r["product_id"], r["version"], f"`{r['commit_sha'][:12]}`", r["time"], r["run_id"], r["order_id"], r.get("notes", "")[:120], r["_file"]] for r in releases]
    splice(ROOT / "RELEASES.md", "Releases", "Every release of every product, from `releases/*.jsonl`.\n\n"
           + table(["product", "version", "commit", "time (UTC)", "Sim Hours run", "order", "gate notes", "record"], body))

    # RESULTS.md: per stage
    by_stage = defaultdict(list)
    for r in ledger:
        by_stage[(r["stage"], r["harness"], r["model"])].append(r)
    stage_rows = [[s, h, m or "-", len(rs), sum(r["calls"] for r in rs), sum(r["tokens_in"] for r in rs), sum(r["tokens_out"] for r in rs),
                   round(sum(r["cost_usd"] for r in rs), 4), round(sum(r["seconds"] for r in rs), 1), sum(1 for r in rs if r["outcome"].startswith("error"))]
                  for (s, h, m), rs in sorted(by_stage.items())]
    total = [["**total**", "", "", len(ledger), sum(r["calls"] for r in ledger), sum(r["tokens_in"] for r in ledger), sum(r["tokens_out"] for r in ledger),
              round(sum(r["cost_usd"] for r in ledger), 4), round(sum(r["seconds"] for r in ledger), 1), sum(1 for r in ledger if r["outcome"].startswith("error"))]]

    # per order (each build and each accepted change). Sim Hours reuses order ids across runs, so an order is
    # (order id, run id); the first release of a product is its build, any later one a change.
    first = {}
    for r in releases:
        first.setdefault(r["product_id"], r["version"])
    released = {(r["order_id"], r["run_id"]): r for r in releases}
    by_order = defaultdict(list)
    for r in ledger:
        by_order[(r["order_id"], r["run_id"])].append(r)
    order_rows = []
    for (oid, run), rs in by_order.items():
        rel = released.get((oid, run))
        kind = "change" if any(r["stage"].endswith("_change") for r in rs) else "new product"
        order_rows.append([oid, run, rs[0]["product_id"], kind, rel["version"] if rel else "not released", len(rs),
                           round(sum(r["cost_usd"] for r in rs), 4), round(sum(r["seconds"] for r in rs), 1)])

    # per delivery
    m = cfg["models"][cfg["routes"]["intake"]["model"]]
    by_run = defaultdict(list)
    for d in deliveries:
        by_run[d["_file"]].append(d)
    deliv_rows = []
    for f, ds in sorted(by_run.items()):
        secs = sorted(d["seconds"] for d in ds)
        tin = sum((d.get("usage") or {}).get("prompt_tokens", 0) for d in ds)
        tout = sum((d.get("usage") or {}).get("completion_tokens", 0) for d in ds)
        cost = (tin * m["in"] + tout * m["out"]) / 1e6
        by_version = defaultdict(int)
        for d in ds:
            by_version[d["served_by_version"] or "-"] += 1
        deliv_rows.append([f, len(ds), round(statistics.median(secs), 3), round(secs[int(0.95 * (len(secs) - 1))], 3), secs[-1],
                           sum((d.get("usage") or {}).get("calls", 0) for d in ds), tin, tout, round(cost / len(ds), 6),
                           ", ".join(f"{k}: {v}" for k, v in sorted(by_version.items())), sum(1 for d in ds if d.get("error"))])

    changes = yaml.safe_load((ROOT / "config" / "routing-changes.yaml").read_text()) if (ROOT / "config" / "routing-changes.yaml").exists() else []
    text = ("Generated from `ledger/`, `deliveries/` and `releases/`. Costs are measured where the provider reports cost and "
            "otherwise computed from reported tokens at the published prices in `config/routes.yaml`.\n\n"
            "### Cost and time per stage\n\n" + table(["stage", "harness", "model", "stage runs", "model calls", "tokens in", "tokens out", "cost USD", "seconds", "errors"], stage_rows + total)
            + "\n\n### Cost and time per order (each build and each accepted change)\n\n" + table(["order", "Sim Hours run", "product", "kind", "release", "stage runs", "cost USD", "stage seconds"], order_rows)
            + "\n\n### Per delivery\n\n" + table(["record", "deliveries", "median s", "p95 s", "max s", "model calls", "tokens in", "tokens out", "model cost per delivery USD", "served by version", "errors"], deliv_rows)
            + "\n\n### Routing changes\n\n" + (table(["date", "change", "reason", "measured effect", "evidence"], [[c["date"], c["change"], c["reason"], c["effect"], c["evidence"]] for c in changes]) if changes else "None yet."))
    splice(ROOT / "RESULTS.md", "Results", text)
    print(f"RELEASES.md: {len(releases)} releases; RESULTS.md: {len(ledger)} stage runs, {len(deliveries)} deliveries")


def publish_checks(work: Path, releases: list[dict]) -> None:
    """Copy the check store (checks, drops, gate records, planted-bug runs) to checks/ once a run is over, with a
    coverage table per product version. During a run it stays in var/examiner/, where no builder's input comes from."""
    import shutil
    src = work / "examiner"
    if not src.exists():
        return
    dst = ROOT / "checks"
    shutil.copytree(src, dst, dirs_exist_ok=True)
    out = ["# Checks", "", "The examiner's checks, the checks it dropped and why, every gate round and the planted-bug runs, "
           "copied from the check store (`var/examiner/`) after the runs by `scripts/report.py`. Builders never received "
           "any of it: see DESIGN.md, *Checks and the gate*.", ""]
    for prod in sorted(d for d in dst.iterdir() if d.is_dir()):
        mold_path = work / "products" / prod.name / "repo" / "mold.yaml"
        for cf in sorted(prod.glob("checks-*.json")):
            version = cf.stem.split("-", 1)[1]
            checks = json.loads(cf.read_text())
            active = [c for c in checks if not c.get("quarantined")]
            mold_rules = []
            sha = next((r["commit_sha"] for r in releases if r["product_id"] == prod.name and r["version"] == version), "")
            if sha and mold_path.exists():                   # the rules of the mold this version was released from
                import subprocess
                text = subprocess.run(["git", "show", f"{sha}:mold.yaml"], cwd=mold_path.parent, capture_output=True, text=True).stdout
                mold_rules = [r["id"] for r in (yaml.safe_load(text) or {}).get("rules") or []]
            by_rule = defaultdict(list)
            for c in active:
                for r in c.get("rules") or []:
                    by_rule[r].append(c["id"])
            rules = sorted(set(mold_rules) | set(by_rule), key=lambda r: (r.startswith("X-"), len(r), r))
            gates = sorted(prod.glob(f"gate-{version}-round*.json"), key=lambda f: int(f.stem.rsplit("round", 1)[1]))
            mut = prod / f"mutation-{version}.json"
            m = json.loads(mut.read_text()) if mut.exists() else None
            out += [f"## {prod.name} {version}", "",
                    f"{len(checks)} checks, {len(active)} active ({len(checks) - len(active)} set aside by adjudication, reason kept in "
                    f"`{cf.name}`); {sum(1 for c in active if c.get('money'))} move money and run 3 times per gate round.", ""]
            out.append(table(["rule", "checks"], [[r, ", ".join(by_rule[r]) or "**none**"] for r in rules]))
            out += ["", "Gate rounds: " + ("; ".join(f"round {f.stem.rsplit('round', 1)[1]}: {json.loads(f.read_text())['passed']}/{json.loads(f.read_text())['checks']}" for f in gates) or "none recorded") + ".",
                    "", f"Planted bugs (`{mut.name}`): " + (f"{m['caught']} of {m['mutants']} caught." if m else "not run.") , ""]
    (dst / "README.md").write_text("\n".join(out) + "\n")
    print(f"checks/: published from {src}")


if __name__ == "__main__":
    main()
