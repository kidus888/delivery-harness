"""Deployment and the traffic channel: run each released version, know which is live, switch without dropping."""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx2


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@dataclass
class Running:
    version: str
    port: int
    proc: subprocess.Popen
    inflight: int = 0
    log: Path | None = None


def start_app(tree: Path, *, product: str, version: str, world_url: str, world_token: str, state: Path,
              guard: dict, llm: dict | None, log: Path, extra_env: dict | None = None) -> Running:
    port = free_port()
    env = {**os.environ, "PORT": str(port), "KIT_VERSION": version, "KIT_PRODUCT": product, "KIT_WORLD_URL": world_url,
           "KIT_WORLD_TOKEN": world_token, "KIT_STATE": str(state), "KIT_GUARD": json.dumps(guard or {}),
           "KIT_LLM_BASE_URL": (llm or {}).get("base_url", ""), "KIT_LLM_KEY": (llm or {}).get("key", ""),
           "KIT_LLM_MODEL": (llm or {}).get("id", ""), "PYTHONDONTWRITEBYTECODE": "1",
           "KIT_PARENT_PID": str(os.getpid()), **(extra_env or {})}
    log.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([sys.executable, "-m", "kit.serve"], cwd=tree, env=env, stdout=log.open("ab"), stderr=subprocess.STDOUT)
    return Running(version, port, proc, log=log)


async def healthy(r: Running, timeout: float = 30) -> bool:
    end = time.monotonic() + timeout
    async with httpx2.AsyncClient(timeout=3) as http:
        while time.monotonic() < end:
            if r.proc.poll() is not None:
                return False
            try:
                if (await http.get(f"http://127.0.0.1:{r.port}/health")).json().get("ok"):
                    return True
            except Exception:
                pass
            await asyncio.sleep(0.2)
    return False


def tail(path: Path | None, n: int = 2500) -> str:
    return path.read_text(errors="replace")[-n:] if path and path.exists() else ""


@dataclass
class Product:
    live: Running | None = None
    versions: dict[str, Running] = field(default_factory=dict)


class Traffic:
    """Passes each delivery to the product's live version and records which version served it."""

    def __init__(self):
        self.products: dict[str, Product] = {}
        self.http = httpx2.AsyncClient(timeout=httpx2.Timeout(110, connect=5))

    def add(self, product_id: str, r: Running) -> None:
        self.products.setdefault(product_id, Product()).versions[r.version] = r

    def live_version(self, product_id: str) -> str | None:
        p = self.products.get(product_id)
        return p.live.version if p and p.live else None

    async def switch(self, product_id: str, version: str) -> None:
        """Blue-green: point new deliveries at `version`; the old one finishes what it holds, then stops."""
        p = self.products[product_id]
        old, p.live = p.live, p.versions[version]
        if old and old is not p.live:
            asyncio.create_task(self._drain(product_id, old))

    async def _drain(self, product_id: str, old: Running) -> None:
        for _ in range(600):
            pending = 0
            try:
                pending = (await self.http.get(f"http://127.0.0.1:{old.port}/health")).json().get("pending", 0)
            except Exception:
                break
            if old.inflight == 0 and pending == 0:
                break
            await asyncio.sleep(0.5)
        old.proc.terminate()
        self.products[product_id].versions.pop(old.version, None)

    async def deliver(self, product_id: str, body: dict, timeout: float) -> tuple[dict, str]:
        p = self.products.get(product_id)
        if not p or not p.live:
            return {"status": "rejected", "summary": "no live version of this product"}, ""
        r = p.live                                   # chosen once: a switch mid-request does not move this delivery
        r.inflight += 1
        try:
            resp = await self.http.post(f"http://127.0.0.1:{r.port}/deliver", json=body, timeout=timeout)
            return resp.json(), r.version
        except Exception as e:
            return {"status": "deferred", "summary": f"the app did not answer in time ({type(e).__name__}); the request stays open", "error": True}, r.version
        finally:
            r.inflight -= 1

    def stop_all(self) -> None:
        for p in self.products.values():
            for r in p.versions.values():
                r.proc.terminate()
