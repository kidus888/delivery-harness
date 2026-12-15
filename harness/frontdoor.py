"""The front door: an MCP server that implements Factory contract v1 and carries each product's live traffic."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import time

import uvicorn

from . import config
from .deploy import Traffic
from .kit.mcpx import Tool, ToolError, http_app, make_server, obj
from .orders import Factory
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


async def submit_order(a: dict) -> dict:
    for k in ("order_id", "run_id", "kind", "request_text", "world"):
        if not a.get(k):
            raise ToolError(f"invalid: {k} is required")
    seen = store.one("SELECT product_id FROM orders WHERE order_id=?", a["order_id"])
    if seen:                                                           # the same order_id twice is one order
        return {"accepted": True, "product_id": seen["product_id"], "message": "order already accepted"}
    if a["kind"] == "change":
        pid = a.get("product_id") or ""
        if not store.one("SELECT 1 FROM products WHERE product_id=?", pid):
            return {"accepted": False, "product_id": pid, "message": "unknown product_id for a change order"}
    else:
        pid = f"{slug(a.get('client_name') or 'client', 24)}-{hashlib.sha1(a['run_id'].encode()).hexdigest()[:6]}"
        store.put("products", product_id=pid, client_name=a.get("client_name", ""), created=time.time())
    a.setdefault("client_name", (store.one("SELECT client_name FROM products WHERE product_id=?", pid) or {}).get("client_name", ""))
    store.update("products", "product_id", pid, world=a["world"])
    if store.put("orders", order_id=a["order_id"], run_id=a["run_id"], kind=a["kind"], product_id=pid, body=a, state="queued", stage="", note="", created=time.time()):
        factory.start(a["order_id"])
    return {"accepted": True, "product_id": pid, "message": f"order accepted; working in the background ({a['kind']})"}


async def order_status(a: dict) -> dict:
    row = store.one("SELECT * FROM orders WHERE order_id=?", a.get("order_id", ""))
    if not row:
        raise ToolError("not_found: unknown order_id")
    return {"state": row["state"], "stage": row["stage"] or "", "note": row["note"] or "", "release": json.loads(row["release"]) if row["release"] else None}


async def deliver(a: dict) -> dict:
    rid, pid = a.get("request_id"), a.get("product_id")
    if not rid or not pid:
        raise ToolError("invalid: product_id and request_id are required")
    done = store.one("SELECT result, version FROM deliveries WHERE request_id=?", rid)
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
        result = {"request_id": rid, "status": out.get("status", "deferred"), "served_by_version": version, "summary": str(out.get("summary", ""))[:500]}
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


TOOLS = [
    Tool("describe", "Factory contract v1: who this harness is.", obj({}), describe),
    Tool("submit_order", "Place an order for a new product or a change to a live one. Answers at once; the work runs in the background.",
         obj({"order_id": S, "run_id": S, "kind": {"type": "string", "enum": ["new_product", "change"]}, "product_id": S, "client_name": S, "request_text": S,
              "world": obj({"mcp_url": S, "factory_token": S, "app_token": S, "expires_at": S}), "virtual_now": S, "model_gateway": {"type": "object"}},
             ["order_id", "run_id", "kind", "request_text", "world"]), submit_order),
    Tool("order_status", "Where an order stands.", obj({"order_id": S}, ["order_id"]), order_status),
    Tool("deliver", "A live request for a product. The same request_id twice returns the first result and changes nothing.",
         obj({"product_id": S, "request_id": S, "kind": S, "virtual_now": S, "payload": {"type": "object"}}, ["product_id", "request_id", "kind"]), deliver),
]


class Signed:
    """Refuse calls that do not carry the registration secret and a fresh, valid X-SimHours-Signature."""

    def __init__(self, app, secret: str, max_age: int = 300):
        self.app, self.secret, self.max_age = app, secret.encode(), max_age

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST" or not self.secret:
            return await self.app(scope, receive, send)
        body = b""
        while True:
            msg = await receive()
            body += msg.get("body", b"")
            if not msg.get("more_body"):
                break
        h = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
        if not self.valid(h, body):
            await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"application/json")]})
            return await send({"type": "http.response.body", "body": b'{"error":"bad or missing signature"}'})
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()
        await self.app(scope, replay, send)

    def valid(self, h: dict, body: bytes) -> bool:
        if not hmac.compare_digest(h.get("authorization", ""), "Bearer " + self.secret.decode()):
            return False
        parts = dict(p.split("=", 1) for p in h.get("x-simhours-signature", "").split(",") if "=" in p)
        try:
            if abs(time.time() - int(parts["t"])) > self.max_age:
                return False
        except (KeyError, ValueError):
            return False
        want = hmac.new(self.secret, parts["t"].encode() + b"." + body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(want, parts.get("v1", ""))


def build_app():
    global store, traffic, factory
    config.load_env()
    store, traffic = Store(), Traffic()
    factory = Factory(store, traffic)
    for line in factory.recover():
        print(f"restarted live version: {line}", flush=True)
    if not config.secret():
        print("WARNING: no HARNESS_SECRET set; calls are not authenticated (local testing only).", flush=True)
    return OnStart(Signed(http_app(make_server(config.NAME, config.VERSION, TOOLS)), config.secret()), resume_orders)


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
