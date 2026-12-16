"""The front door: an MCP server that implements Factory contract v1 and carries each product's live traffic."""
from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import os
import time

import uvicorn

from . import config
from .deploy import Traffic
from .kit.mcpx import Tool, ToolError, http_app, make_server, obj
from .orders import Factory, semver
from .repo import slug
from .store import Store, now_iso

S = {"type": "string"}
store: Store
traffic: Traffic
factory: Factory
inflight: dict[str, asyncio.Future] = {}


async def describe(a: dict) -> dict:
    cfg = factory.cfg
    return {"contract_version": "1", "name": config.NAME, "version": config.VERSION, "repo_url": os.environ.get("HARNESS_REPO_URL", ""),
            "harnesses": sorted({r["harness"] for r in cfg["routes"].values()}), "models": sorted({m["id"] for m in cfg["models"].values()})}


def _accepted(pid: str, kind: str) -> dict:
    # the same answer every time for one order_id: a repeat of submit_order must read exactly like the first
    return {"accepted": True, "product_id": pid, "message": f"order accepted ({kind}); the work runs in the background"}


def real_world(world) -> bool:
    """During Check contract the world is synthetic: nothing to discover, build or call. A real world is on https
    (Sim Hours), or on this machine's loopback (the local stand-in, fakeworld/)."""
    url = str(world.get("mcp_url", "")) if isinstance(world, dict) else ""
    return url.startswith(("https://", "http://127.0.0.1:", "http://localhost:"))


async def submit_order(a: dict) -> dict:
    oid = a.get("order_id")
    if not oid:
        raise ToolError("invalid: order_id is required")
    seen = store.one("SELECT product_id, kind, run_id FROM orders WHERE order_id=?", oid)
    if seen and a.get("run_id") and seen["run_id"] and seen["run_id"] != a.get("run_id"):
        # Sim Hours reuses order ids across runs ("halden-order-1" in every Halden run): an earlier run's order with this
        # id is set aside under "<order_id>@<run_id>", and this one is a new order
        store.db.execute("UPDATE orders SET order_id=? WHERE order_id=?", (f"{oid}@{seen['run_id']}", oid))
        store.db.execute("UPDATE ledger SET order_id=? WHERE order_id=?", (f"{oid}@{seen['run_id']}", oid))
        seen = None
    if seen:                                                           # the same order_id twice in one run is one order
        return _accepted(seen["product_id"], seen["kind"])
    kind = "change" if a.get("kind") == "change" else "new_product"
    world, real = a.get("world") or {}, real_world(a.get("world"))
    if kind == "change":
        pid = a.get("product_id") or ""
        if not store.one("SELECT 1 FROM products WHERE product_id=?", pid):
            mine = store.one("SELECT product_id FROM orders WHERE run_id=? AND kind='new_product' ORDER BY created DESC", a.get("run_id", ""))
            if mine:                                                   # a change to this run's product under another name
                pid = mine["product_id"]
            elif real:
                return {"accepted": False, "product_id": pid, "message": "unknown product_id for a change order"}
            else:
                pid = pid or oid
                store.put("products", product_id=pid, client_name=a.get("client_name", ""), created=time.time())
    else:
        pid = f"{slug(a.get('client_name') or 'client', 24)}-{hashlib.sha1(str(a.get('run_id') or oid).encode()).hexdigest()[:6]}"
        store.put("products", product_id=pid, client_name=a.get("client_name", ""), created=time.time())
    a = {**a, "kind": kind, "run_id": a.get("run_id") or "", "request_text": a.get("request_text") or "", "world": world}
    a.setdefault("client_name", (store.one("SELECT client_name FROM products WHERE product_id=?", pid) or {}).get("client_name", ""))
    if real:
        store.update("products", "product_id", pid, world=world)
    stage, note = ("", "") if real else ("contract-check", "synthetic world (Check contract): nothing to build")
    if store.put("orders", order_id=oid, run_id=a["run_id"], kind=kind, product_id=pid, body=a, state="queued", stage=stage, note=note, created=time.time()):
        if real:
            factory.start(oid)
        else:
            print(f"[{oid}] {kind} order on a synthetic world (Check contract): answered, nothing built", flush=True)
    return _accepted(pid, kind)


async def order_status(a: dict) -> dict:
    row = store.one("SELECT * FROM orders WHERE order_id=?", a.get("order_id", ""))
    if not row:
        raise ToolError("not_found: unknown order_id")
    out = {"state": row["state"], "stage": row["stage"] or "", "note": row["note"] or ""}
    rel = json.loads(row["release"]) if isinstance(row["release"], str) and row["release"] else row["release"]
    if isinstance(rel, dict) and rel.get("version"):
        out["release"] = semver(rel["version"])                        # a string such as "1.0.0", not an object
    return out


async def deliver(a: dict) -> dict:
    rid, pid = a.get("request_id"), a.get("product_id")
    if not rid or not pid:
        raise ToolError("invalid: product_id and request_id are required")
    done = store.one("SELECT result, version, product_id FROM deliveries WHERE request_id=?", rid)
    if done and done["product_id"] != pid:
        # request ids are ticket ids ("TK-101") and come again in the next run of a scenario, for that run's product:
        # an earlier product's delivery with this id is set aside, and this one is new
        store.db.execute("UPDATE deliveries SET request_id=? WHERE request_id=?", (f"{rid}@{done['product_id']}", rid))
        done = None
    if done and done["result"]:                                        # the same request_id twice: the first result, nothing changes
        store.db.execute("UPDATE deliveries SET repeats=repeats+1 WHERE request_id=?", (rid,))
        return json.loads(done["result"])
    if rid in inflight:                                                # a retry while the first is still being served
        return await asyncio.shield(inflight[rid])
    fut = inflight[rid] = asyncio.get_running_loop().create_future()
    t0 = time.monotonic()
    try:
        store.put("deliveries", request_id=rid, product_id=pid, kind=a.get("kind", ""), virtual_now=a.get("virtual_now", ""), payload=a.get("payload") or {}, started=time.time())
        out, version = await traffic.deliver(pid, {k: a.get(k) for k in ("product_id", "request_id", "kind", "virtual_now", "payload")}, float(os.environ.get("DELIVER_TIMEOUT", "50")))
        result = {"request_id": rid, "status": out.get("status", "deferred"), "served_by_version": semver(version), "summary": str(out.get("summary", ""))[:2000]}
        secs = round(time.monotonic() - t0, 3)
        run = (store.one("SELECT run_id FROM orders WHERE product_id=? ORDER BY created DESC", pid) or {}).get("run_id", "")
        store.update("deliveries", "request_id", rid, result=result, version=version, seconds=secs, run_id=run)
        store.log("deliveries", run or pid, {**result, "product_id": pid, "kind": a.get("kind"), "virtual_now": a.get("virtual_now"), "time": now_iso(),
                                             "seconds": secs, "usage": out.get("usage") or {}, "error": bool(out.get("error"))})
        fut.set_result(result)
        return result
    except Exception as e:
        fut.set_exception(e)
        raise
    finally:
        inflight.pop(rid, None)
        if fut.done() and fut.exception():
            pass


# contract-check@1.0.0: Sim Hours' plumbing check (start, echo, change). It checks the transport, signing and
# idempotency, not the factory; a repeated request_id gets the first answer again.
_check_answers: dict[str, dict] = {}


async def check_start(a: dict) -> dict:
    if not a.get("run_id"):
        raise ToolError("invalid: run_id is required")
    return _check_answers.setdefault("start:" + str(a["run_id"]), {"accepted": True, "run_id": a["run_id"]})


async def check_echo(a: dict) -> dict:
    if not a.get("request_id"):
        raise ToolError("invalid: request_id is required")
    return _check_answers.setdefault("echo:" + str(a["request_id"]),
                                     {"request_id": a["request_id"], "status": "handled", "payload": a.get("payload")})


async def check_change(a: dict) -> dict:
    if not a.get("request_id"):
        raise ToolError("invalid: request_id is required")
    return _check_answers.setdefault("change:" + str(a["request_id"]),
                                     {"accepted": True, "request_id": a["request_id"], "change": a.get("change")})


TOOLS = [
    Tool("describe", "Factory contract v1: who this harness is.", obj({}), describe),
    Tool("start", "contract-check@1.0.0: start a check run.", obj({"run_id": S, "world": {"type": "object"}}, ["run_id"]), check_start),
    Tool("echo", "contract-check@1.0.0: answer a request with its own payload; the same request_id twice gets the first answer.",
         obj({"payload": {"type": "object"}, "request_id": S}, ["request_id"]), check_echo),
    Tool("change", "contract-check@1.0.0: accept a change request; the same request_id twice gets the first answer.",
         obj({"change": S, "request_id": S}, ["request_id"]), check_change),
    Tool("submit_order", "Place an order for a new product or a change to a live one. Answers at once; the work runs in the background.",
         obj({"order_id": S, "run_id": S, "kind": {"type": "string", "enum": ["new_product", "change"]}, "product_id": S, "client_name": S, "request_text": S,
              "world": obj({"mcp_url": S, "factory_token": S, "app_token": S, "webhook_secret": S, "inbound_url": S, "inbound_secret": S, "expires_at": S}),
              "virtual_now": S, "model_gateway": {"type": "object"}},
             ["order_id"]), submit_order),
    Tool("order_status", "Where an order stands.", obj({"order_id": S}, ["order_id"]), order_status),
    Tool("deliver", "A live request for a product. The same request_id twice returns the first result and changes nothing.",
         obj({"product_id": S, "request_id": S, "kind": S, "virtual_now": S, "payload": {"type": "object"}}, ["product_id", "request_id", "kind"]), deliver),
]


def redact(v):
    """Tokens and secrets (world.factory_token, app_token, webhook_secret, inbound_secret) never reach the log."""
    if isinstance(v, dict):
        return {k: "(hidden)" if any(w in str(k).lower() for w in ("token", "secret", "key")) else redact(x) for k, x in v.items()}
    return [redact(x) for x in v] if isinstance(v, list) else v


def call_summary(body: bytes) -> str:
    """One line on an MCP request for the log: method, tool, and a short excerpt of its arguments."""
    try:
        msg = json.loads(body)
    except ValueError:
        return f"(not JSON, {len(body)} bytes)"
    if not isinstance(msg, dict):
        return f"(a JSON {type(msg).__name__})"
    p = msg.get("params") or {}
    if msg.get("method") == "tools/call":
        return f"tools/call {p.get('name')} {json.dumps(redact(p.get('arguments') or {}), ensure_ascii=False)[:300]}"
    return str(msg.get("method") or "(a response)")


def webhook_keys(secret: str) -> list[bytes]:
    """The HMAC keys a Standard Webhooks secret stands for: `whsec_<base64>` is the base64-decoded key; a secret in
    another form is used as it is."""
    s = secret.strip()
    keys = []
    try:
        keys.append(base64.b64decode(s[6:] if s.startswith("whsec_") else s, validate=True))
    except (ValueError, binascii.Error):
        pass
    return keys + [s.encode()]


def webhook_signature(key: bytes, msg_id: str, timestamp: str, body: bytes) -> str:
    return base64.b64encode(hmac.new(key, f"{msg_id}.{timestamp}.".encode() + body, hashlib.sha256).digest()).decode()


class Signed:
    """Refuse calls not signed the Standard Webhooks way with the registration secret: `webhook-id`,
    `webhook-timestamp` (unix seconds, at most 5 minutes off) and `webhook-signature` (`v1,<base64 HMAC-SHA256 of
    "id.timestamp.body">`, several allowed, space-separated). A repeated `webhook-id` is not run again: it gets the
    first answer, if that answer was a success (a sender retries a failed delivery under the same id)."""

    def __init__(self, app, secret: str, max_age: int = 300):
        self.app, self.max_age, self.on = app, max_age, bool(secret)
        self.keys = webhook_keys(secret) if secret else []
        self.answers: dict[str, tuple[float, list]] = {}     # webhook-id -> (when, the first successful answer)
        self.running: dict[str, asyncio.Event] = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or not self.on:
            return await self.app(scope, receive, send)
        body = b""
        while True:
            msg = await receive()
            body += msg.get("body", b"")
            if not msg.get("more_body"):
                break
        h = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        t0, what = time.monotonic(), call_summary(body)
        if not self.valid(h, body):
            print(f"[call] 401 refused (bad, stale or missing signature) {what} webhook-id={h.get('webhook-id', '')[:40]}", flush=True)
            await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"application/json")]})
            return await send({"type": "http.response.body", "body": b'{"error":"bad, stale or missing webhook signature"}'})
        wid = h["webhook-id"]
        now = time.time()
        self.answers = {k: v for k, v in self.answers.items() if now - v[0] < 2 * self.max_age}
        if wid in self.running:                              # the same id while the first is still running: wait for it
            try:
                await asyncio.wait_for(self.running[wid].wait(), 120)
            except TimeoutError:
                pass
        if wid in self.answers:
            print(f"[call] repeated webhook-id {wid[:40]}: the first answer again, not run twice ({what})", flush=True)
            for m in self.answers[wid][1]:
                await send(m)
            return
        self.running[wid] = done = asyncio.Event()
        sent_body, out = False, []

        async def replay():
            nonlocal sent_body
            if not sent_body:
                sent_body = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        async def keep(m):
            out.append(m)
            await send(m)
        try:
            await self.app(scope, replay, keep)
            status = next((m["status"] for m in out if m["type"] == "http.response.start"), 500)
            if 200 <= status < 300:
                self.answers[wid] = (time.time(), out)
            answer = b"".join(m.get("body", b"") for m in out if m["type"] == "http.response.body")
            err = " TOOL ERROR " + answer.decode(errors="replace")[:300] if b'"isError":true' in answer.replace(b" ", b"") else ""
            print(f"[call] {status} {(time.monotonic() - t0) * 1000:.0f} ms {what} webhook-id={wid[:40]}{err}", flush=True)
        finally:
            self.running.pop(wid, None)
            done.set()

    def valid(self, h: dict, body: bytes) -> bool:
        return signed_ok(self.keys, h, body, self.max_age)


def signed_ok(keys: list[bytes], h: dict, body: bytes, max_age: int = 300) -> bool:
    """Standard Webhooks: a webhook-id, a timestamp at most `max_age` seconds off, and a v1 signature by one of `keys`."""
    wid, ts, sigs = h.get("webhook-id", ""), h.get("webhook-timestamp", ""), h.get("webhook-signature", "")
    try:
        if not wid or abs(time.time() - int(ts)) > max_age:
            return False
    except ValueError:
        return False
    given = [p.split(",", 1)[1] for p in sigs.split() if p.startswith("v1,")]
    return any(hmac.compare_digest(webhook_signature(k, wid, ts, body), g) for k in keys for g in given)


async def read_body(receive) -> bytes:
    chunks, more = [], True
    while more:
        m = await receive()
        chunks.append(m.get("body", b""))
        more = m.get("more_body", False)
    return b"".join(chunks)


async def respond(send, status: int, obj: dict) -> None:
    body = json.dumps(obj).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class Hooks:
    """The world's webhooks to a product (approval.decided, refund.settled), POSTed to the webhook_url given in
    mark_build_complete (/hooks/<product_id>) and signed with that run's world.webhook_secret, not the registration
    secret. Each becomes a delivery to the live app under request_id hook:<webhook-id>, so one re-sent is handled once
    (and the kit records each approval decision once, whatever the webhook-id)."""

    def __init__(self, app, max_age: int = 300):
        self.app, self.max_age, self.tasks = app, max_age, set()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/hooks/"):
            return await self.app(scope, receive, send)
        pid = scope["path"][len("/hooks/"):].strip("/")
        if scope["method"] != "POST":
            return await respond(send, 405, {"error": "POST only"})
        body = await read_body(receive)
        h = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        row = store.one("SELECT world FROM products WHERE product_id=?", pid)
        if not row:
            print(f"[hook] 404 unknown product {pid[:60]}", flush=True)
            return await respond(send, 404, {"error": "unknown product"})
        world = json.loads(row["world"]) if isinstance(row["world"], str) and row["world"] else (row["world"] or {})
        secret = str(world.get("webhook_secret") or "") if isinstance(world, dict) else ""
        if not secret or not signed_ok(webhook_keys(secret), h, body, self.max_age):
            print(f"[hook] 401 refused (bad, stale or missing signature) product={pid} webhook-id={h.get('webhook-id', '')[:40]}", flush=True)
            return await respond(send, 401, {"error": "bad, stale or missing webhook signature"})
        try:
            msg = json.loads(body)
            kind, data = str(msg["type"]), msg.get("data") or {}
            if not isinstance(data, dict):
                raise ValueError("data is not an object")
        except (ValueError, KeyError, TypeError):
            return await respond(send, 400, {"error": "expected {type, timestamp, data}"})
        wid = h["webhook-id"]
        # the virtual clock is the one the shift's deliveries carry; the envelope's timestamp may be the wall clock
        last = store.one("SELECT virtual_now FROM deliveries WHERE product_id=? AND virtual_now != '' ORDER BY started DESC", pid)
        req = {"product_id": pid, "request_id": f"hook:{wid}", "kind": kind, "virtual_now": (last or {}).get("virtual_now") or "",
               "payload": {**data, "event_id": data.get("event_id") or wid}}
        print(f"[hook] {kind} product={pid} webhook-id={wid[:40]} {json.dumps(data, ensure_ascii=False)[:200]}", flush=True)
        task = asyncio.create_task(self._deliver(req))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return await respond(send, 200, {"received": True})

    @staticmethod
    async def _deliver(req: dict) -> None:
        try:
            r = await deliver(req)
            print(f"[hook] {req['kind']} {req['request_id'][:45]}: {r.get('status')} {str(r.get('summary', ''))[:200]}", flush=True)
        except Exception as e:
            print(f"[hook] {req['kind']} {req['request_id'][:45]} failed: {type(e).__name__}: {e}", flush=True)


def build_app():
    global store, traffic, factory
    config.load_env()
    store, traffic = Store(), Traffic()
    factory = Factory(store, traffic)
    for line in factory.recover():
        print(f"restarted live version: {line}", flush=True)
    if not config.secret():
        print("WARNING: no HARNESS_SECRET or SIMHOURS_SIGNING_SECRET set; calls are not authenticated (local testing only).", flush=True)
    return OnStart(Hooks(Signed(http_app(make_server(config.NAME, config.VERSION, TOOLS)), config.secret())), resume_orders)


def resume_orders() -> None:
    for order_id in factory.resume():
        print(f"resumed unfinished order: {order_id}", flush=True)


class OnStart:
    """Runs `fn` once inside the server's event loop, at the first ASGI call (the lifespan startup comes first)."""

    def __init__(self, app, fn):
        self.app, self.fn, self.done = app, fn, False

    async def __call__(self, scope, receive, send):
        if not self.done:
            self.done = True
            self.fn()
        await self.app(scope, receive, send)


def main() -> None:
    app = build_app()
    try:
        uvicorn.run(app, host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8080")), log_level="warning", timeout_graceful_shutdown=3)
    finally:
        traffic.stop_all()


if __name__ == "__main__":
    main()
