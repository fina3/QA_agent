"""Devbox provider protocol shared by the Namespace CLI provider and the local test provider."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

NAME_RE = re.compile(r"^bugscout-[a-z0-9-]{1,48}$")


class ProviderError(Exception):
    """Infrastructure failure. ``transient`` failures may be retried (capped)."""

    def __init__(self, msg: str, transient: bool = True) -> None:
        super().__init__(msg)
        self.transient = transient


@dataclass
class ExecResult:
    returncode: int
    stdout: str
    stderr: str
    elapsed_s: float


def check_name(name: str) -> str:
    """Only coordinator-generated, prefix-tagged names are ever created or expired."""
    if not NAME_RE.match(name):
        raise ValueError(f"refusing devbox name {name!r}: must match {NAME_RE.pattern}")
    return name


SECRET_PATTERNS = [re.compile(r"(token|secret|password|authorization)([=: ]+)(\S+)", re.I)]


def redact(text: str) -> str:
    for p in SECRET_PATTERNS:
        text = p.sub(lambda m: f"{m.group(1)}{m.group(2)}<redacted>", text)
    return text


class DevboxProvider(Protocol):
    kind: str

    def create(self, *, name: str, size: str, ttl_seconds: int) -> str: ...
    def wait_ready(self, name: str, timeout_s: int) -> None: ...
    def exec(self, name: str, command: list[str], timeout_s: int) -> ExecResult: ...
    def upload(self, name: str, local_path: str, remote_path: str) -> None: ...
    def fetch_artifacts(self, name: str, remote_path: str, local_path: str) -> None: ...
    def expire(self, name: str) -> None: ...
    def list_names(self) -> list[dict[str, str]]: ...
