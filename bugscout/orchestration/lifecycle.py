"""Ownership ledger, live-box accounting and the orphan reaper.

A Devbox is "owned" only if (a) its name matches the ``bugscout-`` pattern AND (b) the local
ledger records that this tool created it. The reaper never touches anything else.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import threading
from pathlib import Path
from typing import Any

from .provider import NAME_RE, DevboxProvider

LEDGER = Path(__file__).resolve().parents[2] / "artifacts" / "devbox_ledger.jsonl"
_lock = threading.Lock()


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def ledger_append(record: dict[str, Any], ledger: Path = LEDGER) -> None:
    with _lock:
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with open(ledger, "a") as fh:
            fh.write(json.dumps({"at": _now().isoformat(), **record}) + "\n")


def ledger_names(ledger: Path = LEDGER) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out.setdefault(r["name"], {}).update(r)
    return out


def parse_age(s: str) -> dt.timedelta:
    m = re.fullmatch(r"(\d+)([smhd])", s.strip())
    if not m:
        raise ValueError(f"bad duration {s!r} (use e.g. 30m, 2h)")
    n, unit = int(m.group(1)), m.group(2)
    return dt.timedelta(**{{"s": "seconds", "m": "minutes", "h": "hours", "d": "days"}[unit]: n})


def owned(provider: DevboxProvider, ledger: Path = LEDGER) -> list[dict[str, Any]]:
    known = ledger_names(ledger)
    return [b for b in provider.list_names() if NAME_RE.match(b["name"]) and b["name"] in known]


def list_owned(provider: DevboxProvider | None = None) -> list[dict[str, Any]]:
    from .namespace_cli import NamespaceCliProvider

    return owned(provider or NamespaceCliProvider())


def cleanup_owned(older_than: str = "2h", dry_run: bool = True, provider: DevboxProvider | None = None,
                  ledger: Path = LEDGER) -> list[str]:
    from .namespace_cli import NamespaceCliProvider

    prov = provider or NamespaceCliProvider()
    cutoff = _now() - parse_age(older_than)
    victims = []
    for b in owned(prov, ledger):
        created = dt.datetime.fromisoformat(b["created_at"].replace("Z", "+00:00")) if b.get("created_at") else _now()
        if created <= cutoff:
            victims.append(b["name"])
    for n in victims:
        if dry_run:
            print(f"[dry-run] would expire {n}")
        else:
            prov.expire(n)
            ledger_append({"name": n, "event": "reaped"}, ledger)
            print(f"expired {n}")
    if not victims:
        print("no owned bugscout devboxes older than", older_than)
    return victims
