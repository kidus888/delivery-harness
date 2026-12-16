"""A home per product: a git repository with issues, made and committed to by the harness under its own identity."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import httpx2
import yaml

from . import config

BOT = {"GIT_AUTHOR_NAME": "delivery-harness[bot]", "GIT_AUTHOR_EMAIL": "delivery-harness[bot]@users.noreply.github.com",
       "GIT_COMMITTER_NAME": "delivery-harness[bot]", "GIT_COMMITTER_EMAIL": "delivery-harness[bot]@users.noreply.github.com"}
KIT = Path(__file__).parent / "kit"


_APP_TOKEN: dict = {}


def gh_token() -> str | None:
    """A token for the harness's own GitHub identity.

    Preferred: a GitHub App (HARNESS_GH_APP_ID, HARNESS_GH_APP_KEY = path to its private key, installed on the
    organisation HARNESS_GH_OWNER); repositories, issues and pushes then show the App, not a person. Otherwise
    HARNESS_GH_TOKEN, which should belong to a bot account, not to a person."""
    app_id, key_path, owner = os.environ.get("HARNESS_GH_APP_ID"), os.environ.get("HARNESS_GH_APP_KEY"), os.environ.get("HARNESS_GH_OWNER")
    if not (app_id and key_path and owner):
        return os.environ.get("HARNESS_GH_TOKEN")
    if _APP_TOKEN.get("expires", 0) > time.time() + 300:
        return _APP_TOKEN["token"]
    import jwt
    now = int(time.time())
    assertion = jwt.encode({"iat": now - 60, "exp": now + 540, "iss": str(app_id)}, Path(key_path).read_text(), algorithm="RS256")
    head = {"Authorization": f"Bearer {assertion}", "Accept": "application/vnd.github+json"}
    inst = httpx2.get(f"https://api.github.com/orgs/{owner}/installation", headers=head, timeout=30)
    if inst.status_code == 404:
        inst = httpx2.get(f"https://api.github.com/users/{owner}/installation", headers=head, timeout=30)
    inst.raise_for_status()
    tok = httpx2.post(f"https://api.github.com/app/installations/{inst.json()['id']}/access_tokens", headers=head, timeout=30)
    tok.raise_for_status()
    _APP_TOKEN.update(token=tok.json()["token"], expires=now + 3500)
    return _APP_TOKEN["token"]


def slug(text: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n] or "x"


class Repo:
    def __init__(self, product_id: str):
        self.product_id = product_id
        self.home = config.WORK / "products" / product_id
        self.path = self.home / "repo"
        self.url = ""

    def git(self, *args: str, cwd: Path | None = None, check: bool = True) -> str:
        r = subprocess.run(["git", *args], cwd=cwd or self.path, env={**os.environ, **BOT}, capture_output=True, text=True)
        if check and r.returncode:
            raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:400]}")
        return r.stdout.strip()

    # --- creation ------------------------------------------------------------------------------
    def create(self, client_name: str) -> str:
        """Make the repository and its remote. Returns the remote's address."""
        self.path.mkdir(parents=True, exist_ok=True)
        if not (self.path / ".git").exists():
            self.git("init", "-q", "-b", "main")
        self.url = self._remote(client_name)
        self.git("remote", "remove", "origin", check=False)
        self.git("remote", "add", "origin", self._push_url())
        shutil.copytree(KIT, self.path / "kit", dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        (self.path / "app").mkdir(exist_ok=True)
        (self.path / "app" / "__init__.py").write_text("")
        (self.path / "issues").mkdir(exist_ok=True)
        (self.path / ".gitignore").write_text("__pycache__/\n*.db\n*.db-*\n")
        (self.path / "README.md").write_text(
            f"# {client_name}: {self.product_id}\n\nBuilt and released by delivery-harness. Nobody edits this repository by hand.\n\n"
            "- `mold.yaml`: what the product is built from (rules, services, decisions, defaults).\n"
            "- `app/handlers.py`: the generated decisions, one handler per delivery kind.\n"
            "- `kit/`: the harness's chassis (exactly-once actions, retries, approval guard), copied in unchanged.\n"
            "- `issues/`: the issues each commit names.\n")
        return self.url

    def reopen(self, url: str) -> bool:
        """The repository as it was left before a restart, back to its last commit. False if there is none."""
        if not (self.path / ".git").exists() or not self.git("rev-parse", "-q", "--verify", "HEAD", check=False):
            return False
        self.url = url or ""
        self._push = self.git("remote", "get-url", "origin", check=False)
        self.git("reset", "-q", "--hard", "HEAD")          # a file written but not committed when the process stopped
        return True

    def committed(self, prefix: str) -> str:
        """The newest commit whose subject starts with `prefix`, or ''."""
        for line in self.git("log", "--format=%H %s", check=False).splitlines():
            sha, _, subject = line.partition(" ")
            if subject.startswith(prefix):
                return sha
        return ""

    def show(self, sha: str, rel: str) -> str:
        """A file as it was at one commit."""
        return self.git("show", f"{sha}:{rel}", check=False)

    def _remote(self, client_name: str) -> str:
        base = os.environ.get("SIMHOURS_GIT_REMOTE") or os.environ.get("HARNESS_GIT_REMOTE")
        if base:
            self._push = base if base.endswith(".git") else f"{base.rstrip('/')}/{self.product_id}.git"
            local = Path(self._push[len("file://"):] if self._push.startswith("file://") else self._push)
            if "://" not in self._push.replace("file://", "", 1) and ":" not in self._push.split("/")[0] and not local.exists():
                local.parent.mkdir(parents=True, exist_ok=True)   # a remote that is a directory: a push needs a repository there
                subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(local)], check=True)
            return self._push
        token, owner = gh_token(), os.environ.get("HARNESS_GH_OWNER")
        if token and owner:
            org = os.environ.get("HARNESS_GH_APP_ID") or os.environ.get("HARNESS_GH_ORG")      # an App can only create repositories in an organisation
            self._gh("POST", f"/orgs/{owner}/repos" if org else "/user/repos",
                     {"name": self.product_id, "private": os.environ.get("HARNESS_GH_PUBLIC") != "1", "has_issues": True,
                      "description": f"{client_name}: built by delivery-harness"})
            self._push = f"https://github.com/{owner}/{self.product_id}.git"
            return f"https://github.com/{owner}/{self.product_id}"
        bare = config.WORK / "remotes" / f"{self.product_id}.git"       # no remote configured: a local bare repository
        if not bare.exists():
            bare.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
        self._push = str(bare)
        return f"file://{bare}"

    def _push_url(self) -> str:
        return self._push

    def _gh(self, method: str, path: str, body: dict) -> dict:
        r = httpx2.request(method, "https://api.github.com" + path, json=body, timeout=30,
                           headers={"Authorization": f"Bearer {gh_token()}", "Accept": "application/vnd.github+json"})
        if r.status_code >= 400 and r.status_code != 422:        # 422: the repository already exists
            raise RuntimeError(f"github {path}: {r.status_code} {r.text[:200]}")
        return r.json()

    # --- issues and commits --------------------------------------------------------------------
    def issue(self, title: str, body: str) -> int:
        """Open an issue: a file in issues/, mirrored to the host's tracker when there is one."""
        n = len(list((self.path / "issues").glob("*.md"))) + 1
        if os.environ.get("HARNESS_GH_OWNER") and "github.com" in self.url and gh_token():
            try:
                n = int(self._gh("POST", f"/repos/{os.environ['HARNESS_GH_OWNER']}/{self.product_id}/issues", {"title": title, "body": body})["number"])
            except Exception:
                pass
        (self.path / "issues" / f"{n:04d}-{slug(title)}.md").write_text(f"# #{n} {title}\n\n{body}\n")
        return n

    def commit(self, message: str, issues: list[int], stage_run: str, order_run: str) -> str:
        """Commit everything. The message names the issues and the stage run that made the change."""
        self.git("add", "-A")
        refs = " ".join(f"#{i}" for i in issues) or "none"
        self.git("commit", "-q", "--allow-empty", "-m", f"{message}\n\nIssues: {refs}\nStage-run: {stage_run}\nRun: {order_run}")
        sha = self.git("rev-parse", "HEAD")
        self.push()
        return sha

    def push(self) -> None:
        """Push main. A GitHub token is passed for this one command and never written into the repository's config."""
        url = self.git("remote", "get-url", "origin")
        token = gh_token() if url.startswith("https://github.com/") else None
        if token:
            url = url.replace("https://", f"https://x-access-token:{token}@", 1)
        r = subprocess.run(["git", "push", "-q", url, "HEAD:main"], cwd=self.path, env={**os.environ, **BOT}, capture_output=True, text=True)
        if r.returncode:
            err = r.stderr.strip()[:300]
            print(f"push of {self.product_id} failed: {err.replace(token, '***') if token else err}", flush=True)

    def write(self, rel: str, text: str) -> None:
        """Write a file inside the repository; a path that leaves it is refused (builders are jailed here)."""
        target = (self.path / rel).resolve()
        if not target.is_relative_to(self.path.resolve()) or rel.startswith(("kit/", ".git")):
            raise ValueError(f"refused path {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def read(self, rel: str) -> str:
        p = self.path / rel
        return p.read_text() if p.exists() else ""

    def mold(self) -> dict:
        return yaml.safe_load(self.read("mold.yaml") or "{}")

    def checkout(self, version: str, sha: str) -> Path:
        """A separate working tree of one commit, which a released version runs from."""
        tree = self.home / "versions" / version
        if not tree.exists():
            tree.parent.mkdir(parents=True, exist_ok=True)
            self.git("worktree", "add", "-f", "--detach", str(tree), sha)
        return tree
