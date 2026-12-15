"""The world's MCP server: python -m fakeworld.server --port 9100  ->  http://127.0.0.1:9100/mcp"""
import argparse
import inspect
import os
import threading
import time
from typing import Any

import uvicorn
from mcp.server.mcpserver import Context, MCPServer
from starlette.responses import JSONResponse

from .world import TOOLS, World


def _token(scope) -> str:
    auth = dict(scope["headers"]).get(b"authorization", b"").decode()
    return auth[7:] if auth.lower().startswith("bearer ") else ""


def build_app(w: World):
    """Starlette app with /mcp (factory or app token) and /admin/* (admin token; used by the runner and tests)."""
    server = MCPServer("fakeworld-halden-trail", instructions="Sim Hours stand-in. Call view first.")

    def add(name, fn, factory_only):
        sig = inspect.signature(fn)

        async def tool(ctx: Context, **kw) -> dict[str, Any]:
            kind = w.tokens[(ctx.headers or {}).get("authorization", "")[7:]]
            return w.call(kind, name, kw, fn, factory_only)

        ctx_param = inspect.Parameter("ctx", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=Context)
        tool.__signature__ = sig.replace(parameters=[ctx_param, *list(sig.parameters.values())[2:]],
                                         return_annotation=dict[str, Any])
        tool.__name__ = name
        doc = " ".join(fn.__doc__.split()) + (" Factory token only." if factory_only else "")
        if "idempotency_key" in sig.parameters:
            doc += " A repeated idempotency_key returns the first result and changes nothing."
        server.add_tool(tool, name=name, description=doc)

    for name, (fn, factory_only) in TOOLS.items():
        add(name, fn, factory_only)

    @server.custom_route("/admin/state", methods=["GET"])
    async def state(request):
        return JSONResponse(w.snapshot(with_log=request.query_params.get("log") != "0"))

    @server.custom_route("/admin/control", methods=["POST"])
    async def control(request):
        return JSONResponse(w.control(**await request.json()))

    inner = server.streamable_http_app(json_response=True, stateless_http=True, host="127.0.0.1")

    async def gate(scope, receive, send):
        if scope["type"] == "http":
            admin = scope["path"].startswith("/admin")
            if not (_token(scope) == w.admin_token if admin else _token(scope) in w.tokens):
                return await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
        await inner(scope, receive, send)

    return gate


def start_in_thread(w: World, port: int = 0, host: str = "127.0.0.1"):
    """Serve the world in a background thread. Returns (uvicorn server, base url). Stop with server.should_exit = True."""
    srv = uvicorn.Server(uvicorn.Config(build_app(w), host=host, port=port, log_level="warning"))
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        time.sleep(0.02)
    return srv, f"http://{host}:{srv.servers[0].sockets[0].getsockname()[1]}"


def add_token_args(ap):
    env = os.environ.get
    ap.add_argument("--factory-token", default=env("FAKEWORLD_FACTORY_TOKEN", "factory-test-token"))
    ap.add_argument("--app-token", default=env("FAKEWORLD_APP_TOKEN", "app-test-token"))
    ap.add_argument("--admin-token", default=env("FAKEWORLD_ADMIN_TOKEN", "admin-test-token"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=9100)
    ap.add_argument("--host", default="127.0.0.1")
    add_token_args(ap)
    a = ap.parse_args()
    print(f"fakeworld (Halden Trail) at http://{a.host}:{a.port}/mcp", flush=True)
    uvicorn.run(build_app(World(a.factory_token, a.app_token, a.admin_token)), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
