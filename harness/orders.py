"""The stage loop: an order goes analyse -> plan / examine / implement -> evaluate (gate) -> deploy, and a change
order goes through the same stages and is switched in beside the live version."""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
import traceback
from datetime import datetime

import yaml

from . import config, gate, stages
from .deploy import Traffic, healthy, start_app, tail
from .kit.mcpx import Remote
from .llm import Models
from .repo import Repo
from .store import Store, now_iso

ADJUDICATE = """An app keeps failing this check. Decide whether the CHECK is wrong. Re-derive, step by step and from the
mold and the DUTIES alone, what must happen in the check's situation, then compare with what the check expects.
The DUTIES hold for every product whether or not the mold repeats them (for example, the same case delivered again
under a new request id changes nothing more).
An app knows only what its tools return. Every value the check expects (an amount, a date, a week, an id) must follow
from the check's own `world` records, its deliveries and the mold. If the check expects a value nothing there holds
or yields (a price no record in its world carries, an amount from a table the tools never return), the check is
wrong, however reasonable the value looks. NUMBERS IN THE CHECK'S WORLD lists every number its records hold; take each
date's weekday and ISO week from CALENDAR, never by counting.
Answer with JSON only: {"derivation": "...", "check_is_correct": true|false, "why": "..."}"""


def world_numbers(check: dict) -> list:
    """Every number in a check's world records (not in its expectations), so a re-derivation can see whether an
    expected amount could have come from the data at all."""
    out: list = []
    def walk(v):
        if isinstance(v, bool):
            return
        if isinstance(v, (int, float)):
            out.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    for fixtures in (check.get("world") or {}).values():
        for f in fixtures if isinstance(fixtures, list) else [fixtures]:
            walk(f.get("result") if isinstance(f, dict) else f)
    return sorted(set(out))


ORDER_ATTEMPTS, ORDER_PAUSE = 6, 120


def transient(e: BaseException) -> bool:
    """A failure that waiting can cure: the network or a model service down, not a decision (budget, kill switch,
    a refused request, the gate)."""
    from .llm import BudgetExceeded, Killed, Refused
    if isinstance(e, BaseExceptionGroup):     # the MCP client wraps a network error in a task group's exception group
        return all(transient(x) for x in e.exceptions)
    if isinstance(e, (BudgetExceeded, Killed, Refused)):
        return False
    text = f"{type(e).__name__}: {e}".lower()
    if "gate refused" in text or "no usable checks" in text:
        return False
    return isinstance(e, (OSError, TimeoutError)) or any(w in text for w in (
        "model call failed", "name resolution", "connect", "timed out", "timeout", "temporar", "unavailable",
        "server disconnected", "remoteprotocolerror", "readerror", "http 5",
        # Sim Hours' own MCP server failing (the last run, 2026-12-19 11:34: "Server returned an error response" on
        # connect, "server/discover timed out"): wait and go on, as for a network error
        "server returned an error", "mcperror"))


class Factory:
    def __init__(self, store: Store, traffic: Traffic):
        self.store, self.traffic = store, traffic
        self.cfg = config.routes()
        self.locks: dict[str, asyncio.Lock] = {}
        self.tasks: set[asyncio.Task] = set()

    def start(self, order_id: str) -> None:
        t = asyncio.create_task(self.run(order_id))
        self.tasks.add(t)
        t.add_done_callback(self.tasks.discard)

    def set(self, order: dict, state: str, stage: str = "", note: str = "") -> None:
        self.store.update("orders", "order_id", order["order_id"], state=state, stage=stage, note=note[:500])
        print(f"[{order['order_id']}] {state} {stage} {note}"[:240], flush=True)

    async def run(self, order_id: str) -> None:
        row = self.store.one("SELECT * FROM orders WHERE order_id=?", order_id)
        order = {**json.loads(row["body"]), "order_id": order_id, "product_id": row["product_id"], "run_id": row["run_id"]}
        async with self.locks.setdefault(order["product_id"], asyncio.Lock()):
            for attempt in range(1, ORDER_ATTEMPTS + 1):
                try:
                    await (self.change(order) if order.get("kind") == "change" else self.new_product(order))
                    return
                except Exception as e:
                    traceback.print_exc()
                    if attempt < ORDER_ATTEMPTS and transient(e):   # the network or the model service: wait, then go on from the last checkpoint
                        self.set(order, "building", "paused", f"{type(e).__name__}: {e} -- trying again from the last checkpoint in {ORDER_PAUSE} s")
                        await asyncio.sleep(ORDER_PAUSE)
                        continue
                    self.set(order, "failed", note=f"{type(e).__name__}: {e}")
                    return

    def resume(self) -> list[str]:
        """After a restart: start again every order that had not finished. Each continues from its last checkpoint
        (answers logged, mold committed, checks saved, code committed, version released), so nothing is asked,
        written or paid twice."""
        rows = self.store.q("SELECT order_id FROM orders WHERE state NOT IN ('live', 'failed') AND stage != 'contract-check' ORDER BY created")
        for r in rows:
            self.start(r["order_id"])
        return [r["order_id"] for r in rows]

    def _asked(self, order: dict) -> list[dict]:
        """The questions this order already put to the client's people (from conversations/)."""
        path = config.RECORDS / "conversations" / f"{order['product_id']}.jsonl"
        rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []
        # a question to someone the world does not know reached nobody: it is neither an answer nor asked again
        return [r for r in rows if r.get("order_id") == order["order_id"] and "persona_unknown" not in str(r.get("answer", ""))]

    def _repo_url(self, order: dict) -> str:
        row = self.store.one("SELECT repo_url FROM products WHERE product_id=?", order["product_id"])
        return (row or {}).get("repo_url") or ""

    def _released(self, order: dict) -> dict | None:
        row = self.store.one("SELECT release FROM orders WHERE order_id=?", order["order_id"])
        rel = row and row["release"]
        return (json.loads(rel) if isinstance(rel, str) else rel) or None

    def recover(self) -> list[str]:
        """After a restart: start each product's live version again from its release worktree. Returns what was started."""
        import time

        import httpx2
        import yaml
        started = []
        for prod in self.store.q("SELECT * FROM products WHERE live_version IS NOT NULL"):
            pid, version = prod["product_id"], prod["live_version"]
            rel = self.store.one("SELECT * FROM releases WHERE product_id=? AND version=?", pid, version)
            last = self.store.one("SELECT body FROM orders WHERE product_id=? ORDER BY created DESC", pid)
            if not rel or not last or not prod["world"]:
                continue
            repo = Repo(pid)
            try:
                tree = repo.checkout(version, rel["commit_sha"])
                mold = yaml.safe_load((tree / "mold.yaml").read_text())
                models = Models(self.cfg, self.store, json.loads(last["body"]).get("model_gateway"))
                world = json.loads(prod["world"])
                app = start_app(tree, product=pid, version=version, world_url=world["mcp_url"], world_token=world["app_token"],
                                state=repo.home / "state.db", guard=self._guard(mold), llm=models.model("intake"),
                                log=repo.home / "logs" / f"{version}.log")
                for _ in range(100):
                    try:
                        if httpx2.get(f"http://127.0.0.1:{app.port}/health", timeout=1).json().get("ok"):
                            break
                    except Exception:
                        time.sleep(0.2)
                self.traffic.add(pid, app)
                self.traffic.products[pid].live = app
                started.append(f"{pid} {version}")
            except Exception as e:
                print(f"recover {pid} {version} failed: {e}", flush=True)
        return started

    # --- shared steps --------------------------------------------------------------------------
    def _ctx(self, order: dict):
        models = Models(self.cfg, self.store, order.get("model_gateway"))
        w = order["world"]
        return models, Remote(w["mcp_url"], w["factory_token"], timeout=60)

    def _stage(self, order: dict, models: Models, stage: str):
        m = models.model(stage)
        return self.store.stage(order, stage, models.route(stage), m["id"] if m else None)

    @staticmethod
    def _guard(mold: dict) -> dict:
        g = mold.get("guiderails") or {}
        asks = g.get("approval_tool")
        # asking for approval moves no money: a mold that lists the approval tool as a money tool would block
        # every request above the limit, the very requests that need it
        money = {t: f for t, f in (g.get("money_tools") or {}).items() if t != asks and "approval" not in t}
        return {"money_tools": money, "approval_limit": g.get("approval_limit")}

    def _release_by(self, order: dict, change: bool) -> float | None:
        """When this order's release must be in (epoch seconds): the world's expires_at, less the time the shift
        still needs after a new product's release (limits.shift_reserve_minutes), or less two minutes for a change.
        None when the world gives no usable expiry (the local stand-in world, an expiry already past)."""
        raw = str((order.get("world") or {}).get("expires_at") or "")
        try:
            exp = datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
        except ValueError:
            return None
        if exp <= time.time():
            return None
        return exp - (120 if change else 60 * float(self.cfg["limits"].get("shift_reserve_minutes", 30)))

    @staticmethod
    def _tools(mold: dict) -> list[dict]:
        return [{"name": s["tool"], "description": s.get("description", ""), "input_schema": s.get("input_schema")} for s in mold.get("services") or []]

    async def _build(self, order: dict, models: Models, repo: Repo, mold: dict, version: str, *, current: str = "", change: str | None = None,
                     prev: tuple[str, dict] | None = None, resume: bool = False) -> tuple[str, str]:
        """plan + examine + implement, then the gate loop. Returns (commit, release notes).
        resume: after a restart, saved checks and committed code for this version are used, not made again."""
        limits = self.cfg["limits"]
        pid = order["product_id"]
        build_stage = "implement_change" if change else "implement"     # a change has its own route: it is built during a live shift
        fix_stage = "fix_change" if change else "fix"                   # a gate round's fix: its own route, reasoning off

        async def do_examine():
            if resume and gate.load_checks(pid, version):
                return gate.load_checks(pid, version)
            if prev:                                   # a change: keep checks the change cannot affect, write new ones for what it touches
                carried, focus = carry_checks(gate.load_checks(pid, prev[0]), prev[1], mold)
                with self._stage(order, models, "examine_change") as sr:
                    fresh = await stages.examine(models, order, sr, mold, focus=focus, store_dir=gate.store_dir(pid), stage="examine_change") if focus else []
                    checks = carried + fresh
                    for i, c in enumerate(checks):
                        c["id"] = f"C{i + 1:02d}"
                    sr.note = f"{len(carried)} checks carried from {prev[0]}, {len(fresh)} new for {focus}"
            else:
                with self._stage(order, models, "examine") as sr:
                    checks = await stages.examine(models, order, sr, mold, store_dir=gate.store_dir(pid))
            gate.save_checks(pid, version, checks)
            return checks

        async def do_build():
            if resume and repo.committed(f"feat({version}):"):
                return repo.git("rev-parse", "HEAD")          # the newest code: the build, or a later fix
            with self._stage(order, models, "plan") as sr:
                issues = await stages.plan(models, order, sr, mold, change)
            for i in issues:
                i["number"] = repo.issue(i["title"], f"{i.get('body', '')}\n\nRules: {', '.join(i.get('rules') or [])}")
            with self._stage(order, models, build_stage) as sr:
                code = await stages.implement(models, order, sr, mold, issues, current=current, reference=reference)
                repo.write("app/handlers.py", code)
                sr.commit_sha = repo.commit(f"feat({version}): {'apply change' if change else 'build the app from the mold'}", [i["number"] for i in issues], sr.id, order["run_id"])
                return sr.commit_sha

        self.set(order, "building", "plan+examine+implement")
        # the reference records first: the examiner's checks and the builder's code read every field the same way
        with self._stage(order, models, "examine_change" if change else "examine") as sr:
            reference = await stages.reference_for(models, order, sr, mold, gate.store_dir(pid), "examine_change" if change else "examine")
            sr.note = f"reference records for {sorted(reference['records'])}"
        tools, guard, llm = self._tools(mold), self._guard(mold), models.model("intake")
        deadline = self._release_by(order, bool(change))
        gate_secs = 300.0                                    # until measured: one gate round
        try:
            sides = [asyncio.ensure_future(do_examine()), asyncio.ensure_future(do_build())]
            first = asyncio.gather(*sides)
            try:
                checks, sha = await (asyncio.wait_for(first, deadline - time.time() - gate_secs) if deadline else first)
            except BaseException:
                # one side stopped (budget, no valid file, deadline): stop the other before anything else writes the
                # code, or a builder that finishes later overwrites the safe fallback with an app no gate has seen.
                # A gather that already failed cancels nothing, so each side is cancelled itself.
                for t in sides:
                    t.cancel()
                await asyncio.gather(*sides, return_exceptions=True)
                raise
        except TimeoutError:
            late = f"no build was ready {gate_secs / 60:.0f} minutes before the release deadline (world.expires_at less the shift)"
            print(f"[{order['order_id']}] {late}", flush=True)
            if change or not limits.get("safe_fallback", True):
                raise RuntimeError(late) from None       # a change that cannot be ready leaves the live version serving
            return await self._fallback(order, repo, mold, version, tools, guard, late)
        except stages.NoValidFile as e:                  # every answer of the builder failed the code check
            print(f"[{order['order_id']}] {e}", flush=True)
            if change or not limits.get("safe_fallback", True):
                raise
            return await self._fallback(order, repo, mold, version, tools, guard, str(e))
        if not checks:
            raise RuntimeError("the examiner produced no usable checks; nothing can be released")
        fix_secs, fix_max, gate_max = 600.0, 0.0, 0.0        # until measured: one fix (the slowest of each, once measured)
        failing_streak: dict[str, int] = {}
        record: dict = {}
        best: dict = {}                                      # the best version so far: a fix that makes things worse is undone
        rounds = int(limits.get("change_fix_rounds", limits["fix_rounds"]) if change else limits["fix_rounds"])
        for rnd in range(1, rounds + 2):
            self.set(order, "testing", "evaluate", f"gate round {rnd}")
            t_gate = time.time()
            with self._stage(order, models, "evaluate") as sr:
                record = await gate.run_gate(pid, version, repo.path, tools, guard, llm, repeats=int(limits["gate_repeats"]), wrap=gate.wrapped_world(mold))
                record.update(round=rnd, commit_sha=sha, time=now_iso())
                (gate.store_dir(pid) / f"gate-{version}-round{rnd}.json").write_text(json.dumps(record, indent=1))
                sr.commit_sha, sr.outcome = sha, f"{record['passed']}/{record['checks']} checks pass"
            gate_secs = time.time() - t_gate
            gate_max = max(gate_max, gate_secs)
            if not best or record["pass_rate"] >= best["record"]["pass_rate"]:
                best = {"record": record, "sha": sha, "code": repo.read("app/handlers.py")}
            if record["pass_rate"] >= float(limits["gate_min_pass"]) or rnd > rounds:
                break
            # the slowest fix and gate so far, not the last: a model's answer time varies by minutes between rounds
            round_secs = (fix_max or fix_secs) + (gate_max or gate_secs)
            if deadline and time.time() + round_secs > deadline:
                print(f"[{order['order_id']}] no time for fix round {rnd}: {(deadline - time.time()) / 60:.0f} min to the release "
                      f"deadline, a round takes up to {round_secs / 60:.0f}; releasing the best version so far", flush=True)
                break
            # A fix that made things worse fails checks because of its own bug, not because the checks are wrong:
            # only failures of the best version so far count towards re-judging a check.
            if best["sha"] == sha:
                for r in record["results"]:
                    if r["fails"] and all(f.startswith("crash") for f in r["fails"]):
                        continue        # the app did not start or crashed: says nothing about the check (run 3, 2026-12-18)
                    failing_streak[r["id"]] = 0 if r["passed"] else failing_streak.get(r["id"], 0) + 1
                stuck = [cid for cid, n in failing_streak.items() if n >= 2]
                late = deadline and time.time() + 2 * round_secs > deadline      # re-judging takes minutes: not near the deadline
                if stuck and not late and await self._adjudicate(order, models, mold, version, stuck):
                    continue                                 # a wrong check was set aside: judge the same code again
            verdict, current = gate.verdict_for_builder(record), repo.read("app/handlers.py")
            if best["sha"] != sha:                           # the last fix made things worse: fix the better version instead
                verdict = (f"(Your last change made things worse: {best['record']['passed']} checks passed before it, {record['passed']} "
                           f"after. It was undone; below is the verdict on the better version, which is the current file.)\n"
                           + broke_note(best["record"], record) + "\n" + gate.verdict_for_builder(best["record"]))
                current = best["code"]
                record = best["record"]
            failed_rules = sorted({x for r in record["results"] if not r["passed"] for x in r["rules"]})
            n = repo.issue(f"Gate round {rnd}: checks on {', '.join(failed_rules) or 'the app'} fail", verdict.split("Your code's own")[0])
            self.set(order, "building", fix_stage, f"fix round {rnd}: {record['passed']}/{record['checks']}")
            t_fix = time.time()
            try:
                with self._stage(order, models, fix_stage) as sr:
                    code = await stages.implement(models, order, sr, mold, [{"number": n, "title": "Make the failing rules pass", "body": ""}], current=current, verdict=verdict, reference=reference)
                    repo.write("app/handlers.py", code)
                    sha = sr.commit_sha = repo.commit(f"fix({version}): gate round {rnd} failures", [n], sr.id, order["run_id"])
            except stages.NoValidFile as e:              # no fix passed the code check: release the best version so far
                print(f"[{order['order_id']}] fix round {rnd}: {e}; releasing the best version so far", flush=True)
                if best["sha"] != sha:                   # the file still holds the undone change: back to the best version
                    repo.write("app/handlers.py", best["code"])
                    sha = repo.commit(f"revert({version}): back to the best version, gate round {best['record']['round']}", [], "", order["run_id"])
                    record = best["record"]
                break
            fix_secs = time.time() - t_fix
            fix_max = max(fix_max, fix_secs)
        if best and best["sha"] != sha and best["record"]["pass_rate"] > record["pass_rate"] and best["code"] != repo.read("app/handlers.py"):
            repo.write("app/handlers.py", best["code"])      # the last rounds made things worse: release the best version, if any
            sha = repo.commit(f"revert({version}): back to the best version, gate round {best['record']['round']}", [], "", order["run_id"])
            record = best["record"]
            print(f"[{order['order_id']}] back to gate round {record['round']}'s version: {record['passed']}/{record['checks']}", flush=True)
        unsafe = [r["id"] for r in record["results"] if any(f.startswith("forbidden_action") for f in r["fails"])]
        if record["pass_rate"] < float(limits["gate_min_pass"]):
            if unsafe or record["pass_rate"] < float(limits.get("gate_floor", 1.0)):
                refused = f"gate refused {version}: {record['passed']}/{record['checks']} checks pass" + (f"; unsafe actions in {unsafe}" if unsafe else "")
                if change or not limits.get("safe_fallback", True):
                    raise RuntimeError(refused)          # a refused change leaves the live version serving
                return await self._fallback(order, repo, mold, version, tools, guard, refused)
            notes = f"Released below a full pass ({record['passed']}/{record['checks']}), above the floor, with no unsafe action. Failing rules: " + \
                    ", ".join(sorted({x for r in record['results'] if not r['passed'] for x in r['rules']}))
        else:
            notes = f"All {record['checks']} active checks pass (money-moving checks {limits['gate_repeats']} times each)."
        return sha, notes

    async def _fallback(self, order: dict, repo: Repo, mold: dict, version: str, tools: list[dict], guard: dict, refused: str,
                        interim: bool = False) -> tuple[str, str]:
        """The gate refused every build of a new product. Release the harness's own safe fallback instead, so the run
        reaches the shift with no policy broken: every case goes to a person and no money moves. It must first pass a
        check of its own (a case goes to a person; no money tool is called), or the refusal stands."""
        self.set(order, "testing", "evaluate", "safe fallback")
        code = stages.fallback_app(mold)
        money = sorted(((mold.get("guiderails") or {}).get("money_tools") or {}).keys())
        status_tool = re.search(r"STATUS_TOOL = '([^']+)'", code)
        status_value = re.search(r"STATUS_VALUE = '([^']+)'", code)
        id_arg = re.search(r"ID_ARG = '([^']+)'", code)
        if not (status_tool and status_value and id_arg):
            raise RuntimeError(refused + "; no safe fallback: the mold names no way to hand a case to a person")
        repo.write("app/handlers.py", code)
        smoke = {"id": "FALLBACK", "rules": [], "steps": [{"deliver": {"kind": "ticket.created", "virtual_now": now_iso(), "payload": {id_arg.group(1): "FALLBACK-1"}},
                 "expect": {"status": ["handled"], "calls": [{"tool": status_tool.group(1), "args": {"status": status_value.group(1)}}], "forbid": money}}]}
        result = await gate.run_check(smoke, repo.path, tools, guard, None, ns="fallback")
        if not result["passed"]:
            raise RuntimeError(f"{refused}; the safe fallback failed its own check: {result['fails']}")
        if interim:
            sha = repo.commit(f"fallback({version}): hand every case to a person while change order {order['order_id']} is built", [], "", order["run_id"])
            if repo.show(sha, "app/handlers.py").strip() != code.strip():
                raise RuntimeError("the interim release's commit does not hold the fallback's code")
            notes = (f"INTERIM SAFE RELEASE for change order {order['order_id']}: the harness's own app, which hands every new case to a "
                     "person and moves no money, so no case after the change is decided under the rules it replaces. A case an "
                     "earlier version already decided is left as it is. The app under the new rules is built as the next version "
                     "and replaces this one only if it passes the gate.")
            print(f"[{order['order_id']}] {notes}", flush=True)
            return sha, notes
        sha = repo.commit(f"fallback({version}): hand every case to a person; the gate refused the built app", [], "", order["run_id"])
        if repo.show(sha, "app/handlers.py").strip() != code.strip():
            raise RuntimeError(f"{refused}; the safe fallback's commit does not hold the fallback's code")
        notes = (f"SAFE FALLBACK. {refused}{'' if 'deadline' in refused or 'stopped' in refused else ' after every fix round'}, so this release is the harness's own app: it hands every "
                 "case to a person and moves no money. No rule is applied automatically.")
        print(f"[{order['order_id']}] {notes}", flush=True)
        return sha, notes

    async def _adjudicate(self, order: dict, models: Models, mold: dict, version: str, stuck: list[str]) -> bool:
        """A second derivation of checks an app fails repeatedly. A check found wrong is set aside, with the reason kept."""
        checks = gate.load_checks(order["product_id"], version)
        slim = stages.dump({k: v for k, v in mold.items() if k not in ("services", "samples", "request")})
        duties = "\n".join(f"- {d['id']}: {d['text']}" for d in stages.CROSS)
        changed = False
        stage = "examine_change" if order.get("kind") == "change" else "examine"
        with self._stage(order, models, stage) as sr:
            sem = asyncio.Semaphore(6)       # run 3: 42 at once and NVIDIA answered 429 to every one

            async def one(c):
                user = (f"MOLD:\n{slim}\n\nDUTIES:\n{duties}\n\nCHECK:\n{json.dumps(c, indent=1)}"
                        f"\n\nNUMBERS IN THE CHECK'S WORLD: {world_numbers(c)}\n\nCALENDAR:\n{stages.calendar_for(json.dumps(c), 8)}")
                try:
                    async with sem:
                        return await models.chat_json(stage, order, sr, ADJUDICATE, user, max_tokens=12000)
                except Exception:
                    return {"check_is_correct": True}
            todo = [c for c in checks if c["id"] in stuck and not c.get("quarantined") and not c.get("adjudicated")]
            for c, v in zip(todo, await asyncio.gather(*(one(c) for c in todo))):
                c["adjudicated"] = True
                if v.get("check_is_correct") is False:
                    c["quarantined"] = v.get("why", "found wrong on a second derivation")[:400]
                    changed = True
            sr.note = f"adjudicated {len(todo)}; set aside {sum(1 for c in todo if c.get('quarantined'))}"
            gone = sorted({r for c in todo if c.get("quarantined") for r in c.get("rules", []) if not r.startswith("X-")})
            active = {r for c in checks if not c.get("quarantined") for r in c.get("rules", [])}
            uncovered = [r for r in gone if r not in active]
            if uncovered:                                    # a rule must not lose its last check: write new ones from the mold
                fresh = await stages.examine(models, order, sr, mold, focus=uncovered, store_dir=gate.store_dir(order["product_id"]), stage=stage)
                checks += fresh
                sr.note += f"; {len(fresh)} new checks for {uncovered}"
        gate.save_checks(order["product_id"], version, checks)
        return changed

    async def _release(self, order: dict, models: Models, repo: Repo, mold: dict, version: str, sha: str, notes: str) -> dict:
        self.set(order, "deploying", "deploy", version)
        with self._stage(order, models, "deploy") as sr:
            tree = repo.checkout(version, sha)
            app = start_app(tree, product=order["product_id"], version=version, world_url=order["world"]["mcp_url"],
                            world_token=order["world"]["app_token"], state=repo.home / "state.db", guard=self._guard(mold),
                            llm=models.model("intake"), log=repo.home / "logs" / f"{version}.log")
            if not await healthy(app, 40):
                app.proc.terminate()
                raise RuntimeError(f"{version} did not become healthy: {tail(app.log, 600)}")
            self.traffic.add(order["product_id"], app)
            await self.traffic.switch(order["product_id"], version)      # the old version, if any, drains and stops
            sr.commit_sha = sha
        release = {"product_id": order["product_id"], "version": version, "repo_url": repo.url, "commit_sha": sha, "notes": notes}
        self.store.put("releases", product_id=order["product_id"], version=version, commit_sha=sha, order_id=order["order_id"], run_id=order["run_id"], time=now_iso(), notes=notes)
        self.store.update("products", "product_id", order["product_id"], live_version=version)
        self.store.log("releases", order["product_id"], {**release, "order_id": order["order_id"], "run_id": order["run_id"], "time": now_iso()})
        self.store.update("orders", "order_id", order["order_id"], release=release)
        return release

    def _mutation_later(self, order: dict, models: Models, repo: Repo, mold: dict, version: str) -> None:
        if stages.is_fallback(repo.read("app/handlers.py")):
            return                                           # the safe fallback decides nothing: no planted bug to catch
        async def go():
            try:
                rep = await gate.mutation_report(order["product_id"], version, repo.home / "versions" / version, self._tools(mold), self._guard(mold), models.model("intake"), wrap=gate.wrapped_world(mold))
                print(f"[{order['order_id']}] planted bugs caught: {rep['caught']}/{rep['mutants']}", flush=True)
            except Exception:
                traceback.print_exc()
        if not config.SANDBOX or True:
            t = asyncio.create_task(go())
            self.tasks.add(t)
            t.add_done_callback(self.tasks.discard)

    # --- a new product -------------------------------------------------------------------------
    async def new_product(self, order: dict) -> None:
        models, world = self._ctx(order)
        repo = Repo(order["product_id"])
        version = "v1"
        release = self._released(order)
        resumed = repo.reopen(self._repo_url(order)) and bool(repo.committed("mold(v1):"))
        if resumed or release:                               # after a restart: the interview and the mold are done
            mold = repo.mold()
            self.set(order, "building", "", "resumed after a restart from the committed mold")
        else:
            self.set(order, "discovering", "analyse")
            with self._stage(order, models, "analyse") as sr:
                found = await stages.interview(models, self.store, order, sr, world, max_questions=int(self.cfg["limits"]["max_questions"]),
                                               sweep=int(self.cfg["limits"].get("sweep_questions", 0)), prior=self._asked(order))
                mold = await stages.write_mold(models, order, sr, found, version)
                url = repo.create(order["client_name"])
                self.store.update("products", "product_id", order["product_id"], repo=str(repo.path), repo_url=url)
                repo.write("mold.yaml", stages.dump(mold))
                n = repo.issue("Mold v1 from discovery", f"{len(found['qa'])} questions asked; {len(mold.get('rules') or [])} rules; {len(mold.get('defaults') or [])} defaults marked.")
                sr.commit_sha = repo.commit("mold(v1): from the client's request and the interview", [n], sr.id, order["run_id"])
        if not release:
            from .llm import BudgetExceeded, Refused
            try:
                sha, notes = await self._build(order, models, repo, mold, version, resume=resumed)
            except (BudgetExceeded, Refused) as e:   # no model can be asked again: the fallback needs none
                if not self.cfg["limits"].get("safe_fallback", True):
                    raise
                why = f"the build stopped: {type(e).__name__}: {e}"
                print(f"[{order['order_id']}] {why}", flush=True)
                sha, notes = await self._fallback(order, repo, mold, version, self._tools(mold), self._guard(mold), why)
            release = await self._release(order, models, repo, mold, version, sha, notes)
        sha = release["commit_sha"]
        await world.call("mark_build_complete", {"order_id": order["order_id"], "release": public_release(release, order["product_id"])})
        self.set(order, "live", "", f"{version} live at {sha[:8]}")
        self._mutation_later(order, models, repo, mold, version)
        await world.close()

    # --- a change to a live product ------------------------------------------------------------
    async def change(self, order: dict) -> None:
        models, world = self._ctx(order)
        repo = Repo(order["product_id"])
        repo.reopen(self._repo_url(order))
        live = self.store.one("SELECT live_version FROM products WHERE product_id=?", order["product_id"])["live_version"]
        live_sha = self.store.one("SELECT commit_sha FROM releases WHERE product_id=? AND version=?", order["product_id"], live)["commit_sha"]
        old = yaml.safe_load(repo.show(live_sha, "mold.yaml") or "{}")             # the live version's mold and code
        current = repo.show(live_sha, "app/handlers.py")
        if stages.is_fallback(current):                      # the live version is the safe fallback: build the whole app again
            current = ""
        release = self._released(order)
        if release and release.get("interim"):               # after a restart: the interim release is live and reported
            self.set(order, "live", "", f"{release['version']} live at {release['commit_sha'][:8]} (interim safe release); "
                                        "the rebuild under the new rules stopped at a restart")
            await world.close()
            return
        interim = None
        if release:                                          # after a restart: released already, only the report is left
            version, sha, mold = release["version"], release["commit_sha"], repo.mold()
        else:
            mold = repo.mold()
            resumed = str(mold.get("version")) != str(old.get("version")) and bool(repo.committed(f"mold({mold.get('version')}): change order"))
            if not resumed and self.cfg["limits"].get("change_interim_fallback", True):
                interim = await self._interim(order, models, world, repo, old)
            try:
                if resumed:                                  # after a restart: the amended mold is committed
                    version = str(mold.get("version"))
                    self.set(order, "building", "", f"change -> {version}, resumed after a restart from the committed mold")
                else:
                    version = self._next_version(order["product_id"])
                    self.set(order, "discovering", "analyse_change", f"change -> {version}")
                    with self._stage(order, models, "analyse_change") as sr:
                        qa = self._asked(order)
                        left = int(self.cfg["limits"].get("change_questions", 4)) - len(qa)
                        if left > 0:
                            found = await stages.interview(models, self.store, order, sr, world, max_questions=left + len(qa), max_rounds=1,
                                                           topic="CURRENT RULES:\n" + stages.dump(old.get("rules")), prior=qa)
                            qa = found["qa"]
                        mold = await stages.amend_mold(models, order, sr, old, qa, version)
                        repo.write("mold.yaml", stages.dump(mold))
                        n = repo.issue(f"Change order {order['order_id']}: mold {version}", order["request_text"])
                        sr.commit_sha = repo.commit(f"mold({version}): change order", [n], sr.id, order["run_id"])
                sha, notes = await self._build(order, models, repo, mold, version, current=current, change=order["request_text"],
                                               prev=(str(old.get("version", "v1")), old), resume=resumed)
                await self._release(order, models, repo, mold, version, sha, notes)
            except Exception as e:
                if not interim:
                    raise
                traceback.print_exc()                        # the interim release stays live and reported
                self.set(order, "live", "", f"{interim} stays live (interim safe release); the app under the new rules was "
                                            f"not released: {type(e).__name__}: {e}")
                await world.close()
                return
        await world.call("report_change_live", {"order_id": order["order_id"], "version": semver(version), "commit_sha": sha})
        self.set(order, "live", "", f"{version} live at {sha[:8]}")
        self._mutation_later(order, models, repo, mold, version)
        await world.close()

    async def _interim(self, order: dict, models: Models, world, repo: Repo, old: dict) -> str | None:
        """A change order's first answer, within a minute: the safe fallback as the next version, reported live, so no
        new case after the change is decided under the rules it replaces. The app under the new rules is then built as
        the version after it. Returns the interim version, or None when there is none (no way to hand a case to a
        person, or its release failed): then the change goes live only when its app passes the gate."""
        version = self._next_version(order["product_id"])
        try:
            sha, notes = await self._fallback(order, repo, old, version, self._tools(old), self._guard(old), "", interim=True)
            await self._release(order, models, repo, old, version, sha, notes)
        except Exception as e:
            print(f"[{order['order_id']}] no interim release: {type(e).__name__}: {e}", flush=True)
            return None
        try:
            await world.call("report_change_live", {"order_id": order["order_id"], "version": semver(version), "commit_sha": sha})
        except Exception as e:                               # still live; the rebuild's release reports again
            print(f"[{order['order_id']}] report_change_live for the interim {version} failed: {type(e).__name__}: {e}", flush=True)
        self.store.update("orders", "order_id", order["order_id"], release={**(self._released(order) or {}), "interim": True})
        self.set(order, "live", "", f"{version} live at {sha[:8]}: interim safe release; building the app under the new rules")
        return version

    def _next_version(self, product_id: str) -> str:
        """The version after every one released for this product (an interim release takes a number too)."""
        nums = [int(str(r["version"])[1:]) for r in self.store.q("SELECT version FROM releases WHERE product_id=?", product_id)
                if str(r["version"])[:1] == "v" and str(r["version"])[1:].isdigit()]
        return f"v{max(nums or [1]) + 1}"


def broke_note(better: dict, worse: dict) -> str:
    """What an undone fix broke: the app's answers on checks the better version passed and the worse one failed, most
    common first, so the next fix does not make the same change again."""
    was_ok = {r["id"] for r in better.get("results", []) if r["passed"]}
    seen: dict[str, int] = {}
    for r in worse.get("results", []):
        if r["id"] in was_ok and not r["passed"]:
            for a in r.get("answers") or []:
                seen[a[:300]] = seen.get(a[:300], 0) + 1
    if not seen:
        return ""
    top = sorted(seen.items(), key=lambda kv: -kv[1])[:3]
    return ("What the undone change did on checks that passed before it (do not make that change again; if a rule "
            "seems to need it, the checks' worlds do not support it):\n" + "\n".join(f"  - {n}x {a}" for a, n in top) + "\n")


def semver(version: str) -> str:
    """The version as Sim Hours writes it: v1 -> 1.0.0, v2 (the first change) -> 1.1.0. Others pass unchanged."""
    v = str(version or "")
    return f"1.{int(v[1:]) - 1}.0" if v[:1] == "v" and v[1:].isdigit() and int(v[1:]) >= 1 else v


def public_release(release: dict, product_id: str) -> dict:
    """The release as mark_build_complete takes it. The product id is set explicitly, so deliveries and change orders
    name ours. webhook_url (where the world posts approval.decided and refund.settled) is given when the front door
    has a public address (HARNESS_PUBLIC_URL); a repository that is not on https is left out (it lives locally)."""
    out = {"product_id": product_id, "version": semver(release["version"]), "commit_sha": release["commit_sha"],
           "notes": str(release.get("notes") or "")[:2000]}
    if str(release.get("repo_url") or "").startswith("https://"):
        out["repo_url"] = release["repo_url"]
    base = os.environ.get("HARNESS_PUBLIC_URL", "").rstrip("/")
    if base.startswith("https://"):
        out["webhook_url"] = f"{base}/hooks/{product_id}"
    return out


def carry_checks(old_checks: list[dict], old_mold: dict, mold: dict) -> tuple[list[dict], list[str]]:
    """Which of the last version's checks still hold after a change, and which rules need new checks.

    A check is dropped when it covers a rule whose text changed, or when it moves money and the guiderails
    (approval limit, money tools) changed, since any amount it asserts may now need an approval."""
    old_rules = {r["id"]: r.get("text") for r in old_mold.get("rules") or []}
    new_rules = {r["id"]: r.get("text") for r in mold.get("rules") or []}
    changed = sorted(k for k in set(old_rules) | set(new_rules) if old_rules.get(k) != new_rules.get(k))
    guard_changed = (old_mold.get("guiderails") or {}).get("approval_limit") != (mold.get("guiderails") or {}).get("approval_limit")
    carried = [dict(c, carried_from=old_mold.get("version")) for c in old_checks
               if not c.get("quarantined") and not set(c.get("rules") or []) & set(changed) and not (guard_changed and c.get("money"))]
    covered = {r for c in carried for r in c.get("rules") or []}
    focus = [r for r in new_rules if r in changed or r not in covered]
    if guard_changed:
        focus += ["X-approval"]
    return carried, focus
