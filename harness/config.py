"""Settings from the environment and config/routes.yaml."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("HARNESS_ROOT", Path(__file__).resolve().parent.parent))
SANDBOX = bool(os.environ.get("SIMHOURS_WORKDIR"))
WORK = Path(os.environ.get("SIMHOURS_WORKDIR") or os.environ.get("HARNESS_WORK") or ROOT / "var")
RECORDS = Path(os.environ.get("HARNESS_RECORDS") or (WORK / "records" if SANDBOX else ROOT))
NAME, VERSION = "delivery-harness", "0.1.0"


def load_env(path: Path | None = None) -> None:
    """Read KEY=value lines from .env into the environment without overriding what is already set."""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def routes() -> dict:
    cfg = yaml.safe_load((ROOT / "config" / "routes.yaml").read_text())
    for stage, model in _overrides("ROUTE_MODEL_").items():      # e.g. ROUTE_MODEL_IMPLEMENT=small
        cfg["routes"][stage]["model"] = model
    for name, mid in _overrides("MODEL_ID_").items():            # e.g. MODEL_ID_LARGE=gpt-x (gateway model names)
        cfg["models"][name]["id"] = mid
    if os.environ.get("MODEL_PROVIDER") or (SANDBOX and os.environ.get("SIMHOURS_MODEL_OPENAI_BASE_URL")):
        for m in cfg["models"].values():
            m["provider"] = os.environ.get("MODEL_PROVIDER", "gateway")
    for name, value in _overrides("LIMIT_").items():                # e.g. LIMIT_FIX_ROUNDS=2, LIMIT_GATE_FLOOR=0.95
        cfg["limits"][name] = yaml.safe_load(value)
    if os.environ.get("SIMHOURS_BUDGET_USD"):
        cfg["limits"]["budget_usd"] = float(os.environ["SIMHOURS_BUDGET_USD"]) * 0.45   # build + change + live reads share it
    return cfg


def _overrides(prefix: str) -> dict[str, str]:
    return {k[len(prefix):].lower(): v for k, v in os.environ.items() if k.startswith(prefix) and v}


def secret() -> str:
    return (os.environ.get("HARNESS_SECRET") or os.environ.get("SIMHOURS_SIGNING_SECRET")
            or os.environ.get("SIMHOURS_REGISTRATION_SECRET") or "")
