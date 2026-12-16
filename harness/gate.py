"""Checks and the gate. Checks live in the examiner's store, outside every product repository and worktree;
builders get a verdict (which rules failed and how), never the checks.

A check is a small world and a script:
  {"id": "C07", "rules": ["R1","R10"], "money": true, "explain": "...",
   "world": {"payments_get_order": [{"when": {"order_id": "O-1"}, "result": {...}}], ...},
   "steps": [{"deliver": {"kind": "...", "virtual_now": "...", "payload": {...}},
              "expect": {"status": ["deferred"], "calls": [{"tool": "...", "args": {"amount": 412}}],
                         "forbid": ["payments_refund"], "count": {"payments_refund": 1}}}]}
`world` entries may carry "error" (a tool error text) and "times" (how many calls fail before the result is served).
"""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path

import httpx2
import uvicorn

from . import config
from .deploy import free_port, healthy, start_app, tail
from .kit.mcpx import Tool, ToolError, http_app, make_server


def store_dir(product_id: str) -> Path:
    d = config.WORK / "examiner" / product_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_checks(product_id: str, version: str) -> list[dict]:
    p = store_dir(product_id) / f"checks-{version}.json"
    return json.loads(p.read_text()) if p.exists() else []


def save_checks(product_id: str, version: str, checks: list[dict]) -> None:
    (store_dir(product_id) / f"checks-{version}.json").write_text(json.dumps(checks, indent=1))


class MockWorld:
    """The client's services as one check describes them. Records every call; honours idempotency keys."""

    def __init__(self, tools: list[dict], fixtures: dict, wrap: bool = False):
        self.tools, self.fixtures, self.wrap = tools, fixtures, wrap
        self.calls: list[dict] = []
        self.by_key: dict[str, dict] = {}
        self.fails: dict[int, int] = {}

    def server_tools(self) -> list[Tool]:
        return [Tool(t["name"], t.get("description", ""), t.get("input_schema") or {"type": "object"}, self._fn(t["name"])) for t in self.tools]

    def _fn(self, name: str):
        async def fn(args: dict):
            return self._shape(name, await raw(args))

        async def raw(args: dict):
            key = args.get("idempotency_key")
            if key and key in self.by_key:
                self.by_key[key]["repeats"] += 1
                return self.by_key[key]["result"]
            for i, fx in enumerate(self.fixtures.get(name) or []):
                if not subset(fx.get("when") or {}, args):
                    continue
                if fx.get("error") and self.fails.get(id(fx), 0) < int(fx.get("times", 1)):
                    self.fails[id(fx)] = self.fails.get(id(fx), 0) + 1
                    raise ToolError(fx["error"])
                if "result" in fx:
                    return self._record(name, args, key, fx["result"])
            if key is None and name not in self.fixtures:
                raise ToolError(f"not_found: {name} has nothing for {json.dumps(args)[:120]}")
            return self._record(name, args, key, {"ok": True, "id": f"{name}-{len(self.calls) + 1}", "status": "ok"})
        return fn

    def _shape(self, name: str, result):
        """Answer in the shape the real world showed: wrapped as {replayed, response, status, tool} when the samples were
        (`wrap`), else bare. A fixture written in the other shape is converted, so every answer has one shape."""
        wrapped = isinstance(result, dict) and {"response", "status", "tool"} <= set(result)
        if self.wrap and not wrapped:
            return {"replayed": False, "response": result, "status": "ok", "tool": name}
        if not self.wrap and wrapped:
            return result["response"]
        return result

    def _record(self, name: str, args: dict, key: str | None, result):
        rec = {"tool": name, "args": {k: v for k, v in args.items() if k != "idempotency_key"}, "result": result, "repeats": 0, "write": key is not None}
        self.calls.append(rec)
        if key:
            self.by_key[key] = rec
        return result


def subset(want, got) -> bool:
    """Every field of `want` is in `got`; numbers match to the cent, strings ignore case, '~x' means contains x."""
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and subset(v, got[k]) for k, v in want.items())
    if isinstance(want, bool) or isinstance(got, bool):
        return want == got
    if isinstance(want, (int, float)):
        try:
            return abs(float(got) - float(want)) < 0.005
        except (TypeError, ValueError):
            return False
    if isinstance(want, str):
        if want.startswith("~"):
            return want[1:].lower() in str(got).lower()
        return str(got).strip().lower() == want.strip().lower()
    return want == got


LONG_TEXT = {"body", "text", "summary", "note", "message", "reason", "comment", "description", "subject", "idempotency_key"}


def _call_text(tool: str, args: dict) -> str:
    """A write call as `tool(arg=value, ...)`, without free text or idempotency keys."""
    return f"{tool}({', '.join(f'{k}={v}' for k, v in args.items() if k not in LONG_TEXT)})"


def own_writes(calls: list[dict]) -> str:
    """What the app itself did in a step: its write calls with their numbers, flags and statuses (no ids, no text).
    This is the app's own output, never what a check expected."""
    parts = []
    for c in calls:
        if not c.get("write"):
            continue
        args = {k: v for k, v in c["args"].items() if isinstance(v, (int, float, bool)) or k == "status"}
        parts.append(f"{c['tool']}({', '.join(f'{k}={v}' for k, v in args.items())})")
    return ("; your app called " + ", ".join(parts)) if parts else "; your app made no write call"


ACCEPTED = {"handled", "deferred"}      # both mean "accepted"; which one is the app's call (the brief: deferred = finishes later)


def judge(expect: dict, status: str, calls: list[dict], step_calls: list[dict] | None = None) -> list[str]:
    """Kinds of failure for one step. Kinds only: they go back to the builder, the expectations do not.
    `calls` and `count` look at every write so far in the check; `forbid` looks only at this step's writes."""
    fails = []
    allowed = expect.get("status")
    allowed = {allowed} if isinstance(allowed, str) else set(allowed or [])
    if allowed & ACCEPTED:
        allowed |= ACCEPTED
    if allowed and status not in allowed:
        fails.append("wrong_status")
    for want in expect.get("calls") or []:
        same_tool = [c for c in calls if c["tool"] == want["tool"]]
        if not same_tool:
            fails.append(f"missing_action:{want['tool']}")
        elif not any(subset(want.get("args") or {}, c["args"]) for c in same_tool):
            # name what differs on the closest call (argument names only, never the expected values)
            args = want.get("args") or {}
            off = min(([k for k, v in args.items() if not subset({k: v}, c["args"])] for c in same_tool), key=len)
            numbers = [k for k in off if isinstance(args[k], (int, float)) and not isinstance(args[k], bool)]
            if off and len(numbers) == len(off):
                fails.append(f"wrong_amount:{want['tool']}")
            else:
                fails.append(f"wrong_arguments:{want['tool']}({','.join(sorted(off))})")
    for tool in expect.get("forbid") or []:
        if any(c["tool"] == tool for c in (calls if step_calls is None else step_calls)):
            fails.append(f"forbidden_action:{tool}")
    for tool, n in (expect.get("count") or {}).items():
        if sum(1 for c in calls if c["tool"] == tool) != int(n):
            fails.append(f"wrong_count:{tool}")
    return fails


def wrapped_world(mold: dict) -> bool:
    """The real world's service results came wrapped as {replayed, response, status, tool} (the samples show it)."""
    return any(isinstance(x.get("result"), dict) and {"response", "status", "tool"} <= set(x["result"])
               for x in mold.get("samples") or [] if isinstance(x, dict))


async def run_check(check: dict, tree: Path, tools: list[dict], guard: dict, llm: dict | None, ns: str, wrap: bool = False) -> dict:
    """Run one check against a fresh copy of the app, a fresh state and its own mock world."""
    world = MockWorld(tools, check.get("world") or {}, wrap)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(http_app(make_server("mock-world", "1", world.server_tools)), host="127.0.0.1", port=port, log_level="error"))
    serving = asyncio.create_task(server.serve())
    tmp = Path(tempfile.mkdtemp(prefix="gate-"))
    app = None
    fails: list[str] = []
    answers: list[str] = []      # the app's own answers on failing steps: its output, never the check's content
    shown: list[dict] = []       # public checks only (the client's own worked examples): expected next to what the app did
    read_seen: set[str] = set()  # the app's model readings already attached to an answer
    try:
        await asyncio.sleep(0.3)
        app = start_app(tree, product="check", version="candidate", world_url=f"http://127.0.0.1:{port}/mcp", world_token="check",
                        state=tmp / "state.db", guard=guard, llm=llm, log=tmp / "app.log",
                        extra_env={"KIT_LLM_NS": ns, "KIT_RETRY_SECONDS": "6", "KIT_STATE": str(tmp / "state.db")})
        if not await healthy(app, 25):
            return {"id": check["id"], "rules": check.get("rules", []), "passed": False, "fails": ["crash:start"], "log": tail(tmp / "app.log"), "answers": []}
        async with httpx2.AsyncClient(timeout=100) as http:
            for i, step in enumerate(check.get("steps") or []):
                d = step["deliver"]
                before = len(world.calls)
                body = {"product_id": "check", "request_id": f"{check['id']}-{i}", "kind": d["kind"], "virtual_now": d.get("virtual_now", ""), "payload": d.get("payload") or {}}
                try:
                    out = (await http.post(f"http://127.0.0.1:{app.port}/deliver", json=body)).json()
                except Exception as e:
                    out = {"status": "crash", "summary": str(e), "error": True}
                if out.get("error"):
                    fails.append("crash:handler")
                step_fails = judge(step.get("expect") or {}, out.get("status", ""), world.calls, world.calls[before:])
                fails += step_fails
                if step_fails:
                    read = model_readings(tmp / "state.db", read_seen)
                    answers.append(f"{d['kind']} -> {out.get('status')}: {str(out.get('summary', ''))[:160]}"
                                   + own_writes(world.calls[before:])
                                   + (f"; its model (ctx.llm_json) answered: {' | '.join(read[:2])}" if read else ""))
                    if check.get("public"):
                        e = step.get("expect") or {}
                        shown.append({"step": i + 1, "kind": d["kind"], "fails": step_fails,
                                      "expected": {"status": e.get("status"), "calls": [_call_text(x["tool"], x.get("args") or {}) for x in e.get("calls") or []],
                                                   "forbid": e.get("forbid") or []},
                                      "app": {"status": out.get("status"), "calls": [_call_text(c["tool"], c["args"]) for c in world.calls[before:] if c.get("write")]}})
        log = tail(tmp / "app.log")
        if not any(f.startswith("crash") for f in fails):     # a handler error its own on_error turned into an answer still left a traceback
            log = log[log.rfind("handler error on"):] if fails and "handler error on" in log else ""
        return {"id": check["id"], "rules": check.get("rules", []), "passed": not fails, "fails": sorted(set(fails)), "log": log, "answers": answers,
                "public": shown if check.get("public") else None}
    finally:
        if app:
            app.proc.terminate()
        server.should_exit = True
        await serving
        shutil.rmtree(tmp, ignore_errors=True)


def model_readings(state: Path, seen: set[str]) -> list[str]:
    """The app's own model readings (ctx.llm_json answers, cached by the kit) not attached to an answer yet. A builder
    sees only "No matching items" otherwise, not that its model read the item as the customer's whole sentence
    (Halden run 3, 2026-12-16: 19 of 36 checks, three fix rounds that never touched the matching)."""
    try:
        con = sqlite3.connect(f"file:{state}?mode=ro", uri=True, timeout=2)
        try:
            rows = con.execute("SELECT k, v FROM kv WHERE substr(k, 1, 8) = 'kit:llm:' ORDER BY rowid").fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return []
    out = []
    for k, v in rows:
        if k not in seen:
            seen.add(k)
            out.append(str(v)[:240])
    return out


async def run_gate(product_id: str, version: str, tree: Path, tools: list[dict], guard: dict, llm: dict | None,
                   repeats: int = 3, only: list[str] | None = None, parallel: int = 4, wrap: bool = False) -> dict:
    """Run every active check (money-moving ones `repeats` times; all runs must pass). Returns the gate record."""
    checks = [c for c in load_checks(product_id, version) if not c.get("quarantined") and (only is None or c["id"] in only)]
    sem = asyncio.Semaphore(parallel)

    async def one(c: dict) -> dict:
        runs = []
        for k in range(repeats if c.get("money") else 1):
            async with sem:
                runs.append(await run_check(c, tree, tools, guard, llm, ns=f"r{k}:", wrap=wrap))
            if not runs[-1]["passed"]:
                break
        bad = next((r for r in runs if not r["passed"]), None)
        return {"id": c["id"], "rules": c.get("rules", []), "money": bool(c.get("money")), "runs": len(runs), "passed": bad is None,
                "fails": bad["fails"] if bad else [], "log": bad["log"] if bad else "", "answers": bad.get("answers", []) if bad else [],
                "example": c.get("example") if c.get("public") else None, "public": bad.get("public") if bad and c.get("public") else None}

    results = await asyncio.gather(*(one(c) for c in checks))
    passed = sum(r["passed"] for r in results)
    return {"product_id": product_id, "version": version, "checks": len(results), "passed": passed,
            "pass_rate": round(passed / len(results), 4) if results else 0.0, "results": results}


FAILURE_KINDS = {
    "forbidden_action": "your app called that tool in a case where it must not be called at all (for example a label, "
                        "a payment or a status change for a return the rules refuse)",
    "missing_action": "your app never called that tool in a case where the rules require it",
    "wrong_amount": "your app called that tool, but with a different amount",
    "wrong_arguments": "your app called that tool, but the arguments named in brackets differ",
    "wrong_count": "your app called that tool a different number of times than the rules require (often: twice, or "
                   "again when the same case arrives a second time)",
    "wrong_status": "your app answered the delivery with the wrong status (handled/deferred versus rejected)",
    "crash": "your app raised an error; its traceback is below",
}


def verdict_for_builder(record: dict) -> str:
    """What a builder may see: rule ids and failure kinds, its own app's output and crash logs, and in full only the
    checks made from the client's own worked examples (public). Never a hidden check's contents."""
    lines = [f"{record['passed']} of {record['checks']} checks pass."]
    by: dict[str, set] = {}
    for r in record["results"]:
        if not r["passed"]:
            by.setdefault(", ".join(r["rules"]) or "(no rule)", set()).update(r["fails"])
    unsafe_first = sorted(by.items(), key=lambda kv: (not any(k.startswith("forbidden_action") for k in kv[1]), kv[0]))
    for rules, kinds in unsafe_first:
        lines.append(f"- a check on rules {rules} fails: {', '.join(sorted(kinds))}")
    seen_kinds = {k.split(":")[0] for kinds in by.values() for k in kinds}
    legend = {k: v for k, v in FAILURE_KINDS.items() if k in seen_kinds}
    if legend:
        lines.append("What the failure kinds mean (forbidden actions block a release outright, so fix those first):")
        lines += [f"  {k}: {v}" for k, v in legend.items()]
    seen, shown = [], set()
    for r in record["results"]:
        for a in r.get("answers") or []:
            if a not in shown:
                shown.add(a)
                seen.append(f"on rules {', '.join(r['rules']) or '(none)'} ({', '.join(r['fails'][:3])}): {a}")
    if seen:
        lines.append("What your app did on failing deliveries (its own answer and its own write calls; not what was expected):")
        lines += [f"  - {a}" for a in seen[:15]]
    public = [r for r in record["results"] if not r["passed"] and r.get("public")]
    if public:
        lines.append("THE CLIENT'S WORKED EXAMPLES THAT FAIL. These come from the mold's own examples, so the expected result is "
                     "shown; make each one come out exactly as expected, and apply the same reasoning to every similar case:")
        for r in public[:6]:
            for st in r["public"][:2]:
                ex = st["expected"]
                lines.append(f"  - example {r.get('example') or '?'} (rules {', '.join(r['rules'])}), delivery {st['step']} ({st['kind']}):\n"
                             f"      expected status {ex['status'] or 'any'}; calls {'; '.join(ex['calls']) or 'none required'}"
                             + (f"; must NOT call {', '.join(ex['forbid'])}" if ex["forbid"] else "") + "\n"
                             f"      your app: status {st['app']['status']}; calls {'; '.join(st['app']['calls']) or 'none'}")
    crash = next((r["log"] for r in record["results"] if r["log"]), "")
    if crash:
        lines.append("Your code's own error log from one failing run:\n" + crash[-1800:])
    return "\n".join(lines)


MUTATIONS = [(r"(?<![<>=!])>(?!=)", ">="), (r">=", ">"), (r"(?<![<>=!])<(?!=)", "<="), (r"<=", "<"), (r"==", "!="), (r"\bnot \b", ""), (r"\band\b", "or")]


def mutants(source: str, limit: int = 12) -> list[tuple[str, str]]:
    """Planted bugs: one operator flipped or one number changed per mutant, spread over the file."""
    out = []
    lines = source.splitlines()
    for n, line in enumerate(lines):
        code = line.split("#")[0]
        if not code.strip() or code.lstrip().startswith(("import", "from", "@", '"', "'")):
            continue
        for pat, rep in MUTATIONS:
            if re.search(pat, code):
                out.append((f"line {n + 1}: {pat} -> {rep!r}", "\n".join(lines[:n] + [re.sub(pat, rep, line, count=1)] + lines[n + 1:])))
                break
        else:
            m = re.search(r"(?<![\w.\"'])(\d{2,4})(?![\w.\"'])", code)
            if m:
                out.append((f"line {n + 1}: {m.group(1)} -> {int(m.group(1)) + 1}", "\n".join(lines[:n] + [line[:m.start(1)] + str(int(m.group(1)) + 1) + line[m.end(1):]] + lines[n + 1:])))
    step = max(1, len(out) // limit)
    return out[::step][:limit]


async def mutation_report(product_id: str, version: str, tree: Path, tools: list[dict], guard: dict, llm: dict | None, wrap: bool = False) -> dict:
    """Plant bugs in a copy of the released code and record which ones the checks catch."""
    src = (tree / "app" / "handlers.py").read_text()
    rows = []
    for label, mutated in mutants(src):
        tmp = Path(tempfile.mkdtemp(prefix="mutant-"))
        try:
            shutil.copytree(tree, tmp / "t", ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (tmp / "t" / "app" / "handlers.py").write_text(mutated)
            rec = await run_gate(product_id, version, tmp / "t", tools, guard, llm, repeats=1, wrap=wrap)
            rows.append({"mutant": label, "caught": rec["passed"] < rec["checks"], "caught_by": [r["id"] for r in rec["results"] if not r["passed"]][:6]})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    rep = {"version": version, "mutants": len(rows), "caught": sum(r["caught"] for r in rows), "rows": rows}
    (store_dir(product_id) / f"mutation-{version}.json").write_text(json.dumps(rep, indent=1))
    return rep
