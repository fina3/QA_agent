"""Append-only JSONL run records + reproducibility metadata."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def utc_now() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


def new_run_id(tag: str) -> str:
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}_{tag}_{os.urandom(3).hex()}"


def git_sha() -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def environment_info() -> dict[str, Any]:
    import gymnasium
    import numpy
    import stable_baselines3
    import torch

    lock = ROOT / "requirements.lock"
    npm_lock = ROOT / "app" / "frontend" / "package-lock.json"
    return {
        "python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
        "torch": torch.__version__, "cuda_available": bool(torch.cuda.is_available()),
        "torch_threads": torch.get_num_threads(), "stable_baselines3": stable_baselines3.__version__,
        "gymnasium": gymnasium.__version__, "numpy": numpy.__version__,
        "requirements_lock_sha256": sha256_file(lock) if lock.exists() else None,
        "npm_lock_sha256": sha256_file(npm_lock) if npm_lock.exists() else None,
        "git_sha": git_sha(),
    }


class RunWriter:
    def __init__(self, run_dir: str | Path) -> None:
        self.dir = Path(run_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def append(self, name: str, record: dict[str, Any]) -> None:
        with open(self.dir / name, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def write_json(self, name: str, data: Any) -> Path:
        p = self.dir / name
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str))
        return p


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
