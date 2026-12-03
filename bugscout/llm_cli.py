"""One place that calls the local ``claude`` CLI (subscription, no API key) and records what each call
cost: wall time, tokens, and the CLI's API-equivalent USD estimate. Nobody is billed that amount; it is
the cost-comparison unit used for "cost per verified bug"."""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any


def call(prompt: str, *, model: str, cwd: Path, timeout_s: int = 600, tools: str | None = "Read") -> tuple[str, dict[str, Any]]:
    """Returns (result text, meta). Never raises on model/CLI failure; meta['error'] says what happened."""
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json"]
    if tools:
        cmd += ["--allowedTools", tools]
    t0 = time.monotonic()
    meta: dict[str, Any] = {"model": model}
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s)
        j = json.loads(r.stdout) if r.stdout.strip() else {}
        text = j.get("result", "") if j else r.stderr
        u = j.get("usage") or {}
        meta.update(cost_usd=j.get("total_cost_usd"), input_tokens=u.get("input_tokens"),
                    output_tokens=u.get("output_tokens"), cache_read_tokens=u.get("cache_read_input_tokens"),
                    cache_write_tokens=u.get("cache_creation_input_tokens"), num_turns=j.get("num_turns"))
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        text, meta["error"] = "", type(e).__name__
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
