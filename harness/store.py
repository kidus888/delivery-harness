"""The harness's records: orders, products, releases, deliveries and the stage ledger (SQLite + JSONL files)."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (order_id TEXT PRIMARY KEY, run_id TEXT, kind TEXT, product_id TEXT, body TEXT,
  state TEXT, stage TEXT, note TEXT, release TEXT, created REAL, killed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS products (product_id TEXT PRIMARY KEY, client_name TEXT, repo TEXT, repo_url TEXT,
  live_version TEXT, world TEXT, created REAL);
CREATE TABLE IF NOT EXISTS releases (product_id TEXT, version TEXT, commit_sha TEXT, order_id TEXT, run_id TEXT,
  time TEXT, notes TEXT, PRIMARY KEY (product_id, version));
CREATE TABLE IF NOT EXISTS deliveries (request_id TEXT PRIMARY KEY, product_id TEXT, run_id TEXT, kind TEXT,
  virtual_now TEXT, payload TEXT, result TEXT, version TEXT, started REAL, seconds REAL, repeats INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS ledger (id TEXT PRIMARY KEY, product_id TEXT, order_id TEXT, run_id TEXT, stage TEXT,
  harness TEXT, model TEXT, calls INTEGER, tokens_in INTEGER, tokens_out INTEGER, cost_usd REAL, seconds REAL,
  outcome TEXT, commit_sha TEXT, note TEXT, started TEXT);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | None = None):
        config.WORK.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path or config.WORK / "harness.db", check_same_thread=False, isolation_level=None, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.executescript(SCHEMA)

    def q(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, *args) -> dict | None:
        rows = self.q(sql, *args)
        return rows[0] if rows else None

    def put(self, table: str, **cols) -> bool:
        """Insert a row; False when its primary key already exists."""
        keys = ",".join(cols)
        with self.lock:
            cur = self.db.execute(f"INSERT OR IGNORE INTO {table} ({keys}) VALUES ({','.join('?' * len(cols))})", [_j(v) for v in cols.values()])
            return cur.rowcount == 1

    def update(self, table: str, key: str, key_value: str, **cols) -> None:
        with self.lock:
            self.db.execute(f"UPDATE {table} SET {','.join(k + '=?' for k in cols)} WHERE {key}=?", [*[_j(v) for v in cols.values()], key_value])

    # --- records kept as files, because the submission is graded from files ---------------------------
    def log(self, folder: str, name: str, row: dict) -> None:
        path = config.RECORDS / folder / f"{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock, path.open("a") as f:
            f.write(json.dumps(row, default=str, ensure_ascii=False) + "\n")

    def spent(self, order_id: str) -> float:
        return float(self.one("SELECT COALESCE(SUM(cost_usd),0) c FROM ledger WHERE order_id=?", order_id)["c"])

    @contextmanager
    def stage(self, order: dict, stage: str, route: dict, model_id: str | None):
        """One row of the ledger: a stage run. The body adds usage through the yielded StageRun."""
        run = StageRun(id="sr_" + uuid.uuid4().hex[:10], product_id=order["product_id"], order_id=order["order_id"],
                       run_id=order["run_id"], stage=stage, harness=route.get("harness", "native"), model=model_id or "")
        t0 = time.monotonic()
        try:
            yield run
            run.outcome = run.outcome or "ok"
        except Exception as e:
            run.outcome = f"error: {type(e).__name__}: {e}"[:300]
            raise
        finally:
            run.seconds = round(time.monotonic() - t0, 2)
            row = run.row()
            self.put("ledger", **row)
            self.log("ledger", order["product_id"], row)


class StageRun:
    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.calls = self.tokens_in = self.tokens_out = 0
        self.cost_usd = 0.0
        self.seconds = 0.0
        self.outcome = self.commit_sha = self.note = ""
        self.started = now_iso()

    def add(self, tokens_in: int, tokens_out: int, cost: float) -> None:
        self.calls += 1
        self.tokens_in += tokens_in
        self.tokens_out += tokens_out
        self.cost_usd = round(self.cost_usd + cost, 6)

    def row(self) -> dict:
        keys = "id product_id order_id run_id stage harness model calls tokens_in tokens_out cost_usd seconds outcome commit_sha note started"
        return {k: getattr(self, k) for k in keys.split()}


def _j(v: Any) -> Any:
    return json.dumps(v, default=str) if isinstance(v, (dict, list)) else v
