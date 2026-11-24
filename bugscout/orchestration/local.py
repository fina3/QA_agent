"""Local stand-in for Devboxes: each "box" is a temp directory and commands run as local
subprocesses. Used for tests, dry runs and fault injection (no billing, no network)."""

from __future__ import annotations

import datetime as dt
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from .provider import ExecResult, ProviderError, check_name


class LocalProvider:
    kind = "local"

    def __init__(self, root: str | None = None, faults: dict[str, int] | None = None,
                 python: str = sys.executable) -> None:
        self.root = Path(root or tempfile.mkdtemp(prefix="bugscout-localboxes-"))
        self.faults = dict(faults or {})      # e.g. {"create": 1, "exec:run": 1, "fetch": 1}
        self.python = python
        self.boxes: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, str]] = []

    def _fault(self, key: str) -> None:
        if self.faults.get(key, 0) > 0:
            self.faults[key] -= 1
            raise ProviderError(f"injected fault: {key}", transient=True)

    def _dir(self, name: str) -> Path:
        if name not in self.boxes:
            raise ProviderError(f"no such box {name}", transient=False)
        return Path(self.boxes[name]["dir"])

    def create(self, *, name: str, size: str, ttl_seconds: int) -> str:
        check_name(name)
        self.calls.append(("create", name))
        self._fault("create")
        if name in self.boxes:
            raise ProviderError(f"{name} exists", transient=False)
        d = self.root / name
        (d / "workspaces").mkdir(parents=True, exist_ok=True)
        self.boxes[name] = {"dir": str(d), "created_at": dt.datetime.now(dt.UTC).isoformat()}
        return name

    def wait_ready(self, name: str, timeout_s: int) -> None:
        self._dir(name)

    def _map(self, name: str, path: str) -> Path:
        p = path.replace("/workspaces", str(self._dir(name) / "workspaces"), 1)
        return Path(p)

    def exec(self, name: str, command: list[str], timeout_s: int) -> ExecResult:
        self.calls.append(("exec", name))
        self._fault("exec:" + (command[0] if command else ""))
        box = self._dir(name)
        argv = [self.python if c == "{python}" else str(self._map(name, c)) if c.startswith("/workspaces") else c
                for c in command]
        t0 = time.monotonic()
        try:
            cp = subprocess.run(argv, shell=False, capture_output=True, text=True, timeout=timeout_s,
                                cwd=box / "workspaces")
        except subprocess.TimeoutExpired as e:
            raise ProviderError(f"timeout after {timeout_s}s", transient=True) from e
        return ExecResult(cp.returncode, cp.stdout, cp.stderr, time.monotonic() - t0)

    def upload(self, name: str, local_path: str, remote_path: str) -> None:
        self.calls.append(("upload", name))
        self._fault("upload")
        dst = self._map(name, remote_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, dst)

    def fetch_artifacts(self, name: str, remote_path: str, local_path: str) -> None:
        self.calls.append(("fetch", name))
        self._fault("fetch")
        src = self._map(name, remote_path)
        if not src.exists():
            raise ProviderError(f"missing artifact {remote_path}", transient=False)
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, local_path)

    def expire(self, name: str) -> None:
        self.calls.append(("expire", name))
        box = self.boxes.pop(name, None)
        if box:
            shutil.rmtree(box["dir"], ignore_errors=True)

    def list_names(self) -> list[dict[str, Any]]:
        return [{"name": n, "created_at": b["created_at"]} for n, b in self.boxes.items()]
