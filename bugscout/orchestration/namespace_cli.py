"""Namespace Devbox provider over the installed ``devbox`` CLI.

Only subcommands/flags verified against ``devbox --help`` (CLI 0.0.214, see
docs/DEVBOX_RUNBOOK.md) are used: create, exec, upload, download, expire, list.
All calls use ``subprocess.run(..., shell=False)`` with argument arrays; logs are redacted.
The CLI has no TTL flag, so TTLs are enforced by the coordinator (plus ``--auto_stop_idle_timeout``).
"""

from __future__ import annotations

import json
import shlex
import shutil
import subprocess
import time
from collections.abc import Callable
from typing import Any

from .provider import ExecResult, ProviderError, check_name, redact

Runner = Callable[..., "subprocess.CompletedProcess[str]"]


class NamespaceCliProvider:
    kind = "namespace"

    def __init__(self, *, image: str = "builtin:default", idle_stop: str = "30m", purpose: str = "bugscout",
                 cli: str = "devbox", runner: Runner | None = None, log: Callable[[str], None] | None = None) -> None:
        self.image, self.idle_stop, self.purpose, self.cli = image, idle_stop, purpose, cli
        self._run: Runner = runner or subprocess.run
        self.log = log or (lambda s: None)

    def _call(self, args: list[str], timeout_s: int, check: bool = True) -> ExecResult:
        argv = [self.cli, *args]
        self.log("$ " + redact(" ".join(shlex.quote(a) for a in argv)))
        t0 = time.monotonic()
        try:
            cp = self._run(argv, shell=False, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired as e:
            raise ProviderError(f"timeout after {timeout_s}s: {argv[1]}", transient=True) from e
        except FileNotFoundError as e:
            raise ProviderError("devbox CLI not installed", transient=False) from e
        res = ExecResult(cp.returncode, cp.stdout or "", cp.stderr or "", time.monotonic() - t0)
        if check and cp.returncode != 0:
            raise ProviderError(f"{argv[1]} failed rc={cp.returncode}: {redact(res.stderr[-500:] or res.stdout[-500:])}")
        return res

    @staticmethod
    def available() -> bool:
        return shutil.which("devbox") is not None

    def auth_ok(self) -> bool:
        try:
            return self._call(["auth", "check"], 30, check=False).returncode == 0
        except ProviderError:
            return False

    def create(self, *, name: str, size: str, ttl_seconds: int) -> str:
        check_name(name)
        self._call(["create", f"--name={name}", "--ephemeral", f"--size={size.lower()}", f"--image={self.image}",
                    "--platform=linux", "--no_checkout", f"--auto_stop_idle_timeout={self.idle_stop}",
                    f"--purpose={self.purpose} ttl={ttl_seconds}s"], timeout_s=300)
        return name

    def wait_ready(self, name: str, timeout_s: int) -> None:
        deadline, delay = time.monotonic() + timeout_s, 2.0
        while True:
            try:
                if self.exec(name, ["true"], 60).returncode == 0:
                    return
            except ProviderError:
                pass
            if time.monotonic() > deadline:
                raise ProviderError(f"{name} not ready after {timeout_s}s")
            time.sleep(delay)
            delay = min(delay * 2, 20)

    def exec(self, name: str, command: list[str], timeout_s: int) -> ExecResult:
        check_name(name)
        # remote side runs a login shell; each argument is quoted, so no injection through values
        script = " ".join(shlex.quote(c) for c in command)
        return self._call(["exec", name, "--", "bash", "-lc", script], timeout_s, check=False)

    def upload(self, name: str, local_path: str, remote_path: str) -> None:
        self._call(["upload", check_name(name), local_path, remote_path, "--force", "--mkdir"], timeout_s=600)

    def fetch_artifacts(self, name: str, remote_path: str, local_path: str) -> None:
        self._call(["download", check_name(name), remote_path, local_path, "--force", "--mkdir"], timeout_s=600)

    def expire(self, name: str) -> None:
        self._call(["expire", check_name(name), "--force"], timeout_s=120)

    def list_names(self) -> list[dict[str, Any]]:
        res = self._call(["list", "-o", "json"], timeout_s=60)
        try:
            boxes = json.loads(res.stdout or "[]")
        except json.JSONDecodeError as e:
            raise ProviderError("unparseable devbox list output") from e
        return [{"name": b.get("name", ""), "created_at": b.get("created_at", "")} for b in boxes]
