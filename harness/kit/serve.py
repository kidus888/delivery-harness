"""Serve one version of a product: GET /health, POST /deliver. Run from the product checkout: python -m kit.serve"""
from __future__ import annotations

import asyncio
import importlib
import os
import time
import sys
import traceback

import uvicorn
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import ON_ERROR, Ctx, GuardError, Runtime, Transient, find_handler

rt: Runtime | None = None
background: set[asyncio.Task] = set()


async def run_once(body: dict) -> dict:
    ctx = Ctx(rt, body.get("request_id", ""), body.get("kind", ""), body.get("virtual_now", ""), body.get("payload") or {})
    fn = find_handler(ctx.kind)
    if fn is None:
        return {"status": "rejected", "summary": f"no handler for kind {ctx.kind}", "usage": ctx.usage}
    if ctx.kind == "approval.decided" and ctx.payload.get("approval_id"):
        for k, v in ctx.approval_case(str(ctx.payload["approval_id"])).items():
            ctx.payload.setdefault(k, v)               # the case that asked, when the decision names only the approval
    if ctx.kind == "approval.decided" and ctx.payload.get("approval_id") and ctx.payload.get("decision"):
        # the decision on record before the handler runs: the money guard reads it, and an app that never records
        # it itself still pays after an approval (a duplicate event under a new request id still reads as one)
        ctx.approval_decided(str(ctx.payload["approval_id"]), str(ctx.payload["decision"]))
    try:
        out = await fn(ctx, ctx.payload)
    except Transient:
        raise
    except Exception as exc:
        print(f"handler error on {ctx.request_id} ({ctx.kind}): {traceback.format_exc()}", file=sys.stderr, flush=True)
        out = None
        for h in ON_ERROR:
            try:
                out = await h(ctx, ctx.payload, exc)
            except Exception:
                print(f"on_error failed: {traceback.format_exc()}", file=sys.stderr, flush=True)
        if not isinstance(out, dict):
            kind = "guard" if isinstance(exc, GuardError) else "error"
            out = {"status": "deferred", "summary": f"{kind}: {type(exc).__name__}: {exc}"[:300], "error": True}
    if not isinstance(out, dict) or out.get("status") not in ("handled", "deferred", "rejected"):
        out = {"status": "handled", "summary": str(out)[:300]}
    out["usage"] = ctx.usage
    return out


async def retry_later(body: dict) -> None:
    """A service was down for the whole request. Handlers are exactly-once per key, so running again is safe."""
    delay = 3.0
    for _ in range(40):
        await asyncio.sleep(delay)
        try:
            await run_once(body)
            return
        except Transient:
            delay = min(delay * 1.5, 20)


async def deliver(request):
    body = await request.json()
    try:
        return JSONResponse(await run_once(body))
    except Transient as e:
        task = asyncio.create_task(retry_later(body))
        background.add(task)
        task.add_done_callback(background.discard)
        return JSONResponse({"status": "deferred", "summary": f"a service is unavailable ({e}); finishing when it returns"[:300], "usage": {}})


async def health(request):
    from . import HANDLERS
    return JSONResponse({"ok": True, "version": rt.version, "kinds": sorted(HANDLERS), "pending": len(background), "usage": rt.usage})


def exit_with_parent() -> None:
    """Stop when the harness that started this app is gone, so a stopped or crashed harness leaves no app behind
    (after a restart it starts the live versions again itself)."""
    import threading
    # the harness passes its own id: an app started just as the harness died would otherwise take init for its parent
    parent = int(os.environ.get("KIT_PARENT_PID") or os.getppid())
    if os.getppid() != parent:
        os._exit(0)

    def watch():
        while True:
            time.sleep(2)
            if os.getppid() != parent:
                os._exit(0)
    threading.Thread(target=watch, daemon=True).start()


def main() -> None:
    global rt
    exit_with_parent()
    sys.path.insert(0, os.getcwd())
    rt = Runtime()
    importlib.import_module("app.handlers")
    app = Starlette(routes=[Route("/health", health), Route("/deliver", deliver, methods=["POST"])])
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8100")), log_level="warning")


if __name__ == "__main__":
    main()
