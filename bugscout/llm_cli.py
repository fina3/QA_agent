"""One place that calls the local ``claude`` CLI (subscription, no API key) and records what each call
cost: wall time, tokens, and the CLI's API-equivalent USD estimate. Nobody is billed that amount; it is
the cost-comparison unit used for "cost per verified bug".

Context hygiene (fixed 2026-12-04, after sealed4): ``claude -p`` started inside a git repository puts
recent commit titles into the model's context, and a cwd under the home directory picks up CLAUDE.md
files and project memory. ``call`` therefore refuses a cwd inside any git work tree; by default it runs
in a fresh directory under ``LLM_ROOT`` (outside the home directory and any repository), with no MCP
servers and no saved session. Callers pass files to the model by putting them in that directory.

A hung CLI call is killed with its whole process group when ``timeout_s`` passes (the sealed4 run had a
28-minute hang that ``subprocess.run(timeout=...)`` did not end).
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

LLM_ROOT = Path(os.environ.get("BUGSCOUT_LLM_DIR", "/private/tmp/bugscout-llm"))


class GitContextError(ValueError):
    pass


def in_git_tree(path: Path) -> bool:
    p = Path(path).resolve()
    return any((q / ".git").exists() for q in (p, *p.parents))


def workdir(prefix: str) -> Path:
    """A fresh directory for LLM calls: outside every git repo and outside the home directory."""
    LLM_ROOT.mkdir(parents=True, exist_ok=True)
    d = Path(tempfile.mkdtemp(prefix=prefix + "-", dir=LLM_ROOT))
    if in_git_tree(d) or str(d.resolve()).startswith(str(Path.home().resolve())):
        raise GitContextError(f"LLM work dir {d} is inside a git repo or the home directory")
    return d


def linked_workdir(prefix: str, links: dict[str, Path]) -> Path:
    """A ``workdir`` whose entries are symlinks to directories that may live inside the repo (e.g. a
    run's screenshot folder). The model reads ``<name>/file`` relative to its cwd; the cwd itself is
    outside every git tree, so no repository context is loaded."""
    d = workdir(prefix)
    for name, target in links.items():
        Path(target).mkdir(parents=True, exist_ok=True)
        (d / name).symlink_to(Path(target).resolve())
    return d


def call(prompt: str, *, model: str, cwd: Path | None = None, timeout_s: int = 600,
         tools: str | None = "Read") -> tuple[str, dict[str, Any]]:
    """Returns (result text, meta). Never raises on model/CLI failure; meta['error'] says what happened.
    Raises GitContextError if ``cwd`` is inside a git work tree."""
    cwd = Path(cwd) if cwd is not None else workdir("call")
    if in_git_tree(cwd):
        raise GitContextError(f"refusing to run claude -p in {cwd}: git history would leak into the context")
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json", "--no-session-persistence",
           "--strict-mcp-config"]
    if tools:
        cmd += ["--allowedTools", tools]
    t0 = time.monotonic()
    meta: dict[str, Any] = {"model": model}
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                            text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout_s)
        j = json.loads(out) if out.strip() else {}
        text = j.get("result", "") if j else err
        u = j.get("usage") or {}
        meta.update(cost_usd=j.get("total_cost_usd"), input_tokens=u.get("input_tokens"),
                    output_tokens=u.get("output_tokens"), cache_read_tokens=u.get("cache_read_input_tokens"),
                    cache_write_tokens=u.get("cache_creation_input_tokens"), num_turns=j.get("num_turns"))
        if j.get("is_error"):
            meta["error"] = "cli_error"
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        text, meta["error"] = "", "TimeoutExpired"
    except json.JSONDecodeError:
        text, meta["error"] = "", "JSONDecodeError"
    meta["latency_s"] = round(time.monotonic() - t0, 2)
    return text, meta


def last_json(raw: str, required: tuple[str, ...] = ()) -> dict[str, Any] | None:
    """The LAST JSON object in ``raw`` that has every key in ``required`` (models sometimes correct themselves)."""
    dec = json.JSONDecoder()
    for i in reversed([m.start() for m in re.finditer(r"\{", raw)]):
        try:
            obj, _ = dec.raw_decode(raw[i:])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and all(k in obj for k in required):
            return obj
    return None
