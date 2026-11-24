"""Public, allowlisted UI state shared by the fast and browser adapters.

``PublicUIState`` contains only what a user can see in TaskFlow's UI. It is built from the DOM
by the browser adapter and from the Python client model by the fast adapter. It has no field
for mutations, bug IDs, oracle verdicts or scenario secrets, and ``to_json`` serialises through
an explicit allowlist.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Protocol

STATUSES = ("BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE")


@dataclass(frozen=True)
class CardView:
    id: int
    status: str
    title: str
    priority: str
    assignee: str
    due_date: str | None
    tags: tuple[str, ...]


@dataclass(frozen=True)
class PublicUIState:
    cards: tuple[CardView, ...] = ()          # render order: column by column, top to bottom
    counts: tuple[int, int, int, int] = (0, 0, 0, 0)  # column badges
    modal: str | None = None                  # None | "edit" | "create"
    modal_task_id: int | None = None
    modal_error: bool = False
    search: str = ""                          # applied query shown in the search pill
    filter: str | None = None                 # active status chip
    toast_kind: str | None = None             # None | "success" | "error"
    can_undo: bool = False

    ALLOWLIST = ("cards", "counts", "modal", "modal_task_id", "modal_error", "search", "filter",
                 "toast_kind", "can_undo")

    def card(self, task_id: int | None) -> CardView | None:
        for c in self.cards:
            if c.id == task_id:
                return c
        return None

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k in self.ALLOWLIST:
            v = getattr(self, k)
            if k == "cards":
                v = [c.__dict__ | {"tags": list(c.tags)} for c in v]
            elif isinstance(v, tuple):
                v = list(v)
            out[k] = v
        return out

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.to_json(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


@dataclass
class StepOutcome:
    """What the executor observed while performing one action (evidence for the oracle)."""

    valid: bool
    params: dict[str, Any] = field(default_factory=dict)
    escape_left_open: bool | None = None      # only for CLOSE_DIALOG in a real browser
    csv_text: str | None = None               # only for RELOAD_AND_INSPECT
    overflow_ids: tuple[int, ...] = ()        # only measurable in a real browser
    harness_error: str | None = None          # infrastructure fault, never a product bug
    elapsed_ms: float = 0.0


class ActionExecutor(Protocol):
    kind: str

    def start_episode(self) -> PublicUIState: ...
    def execute(self, action: int, params: dict[str, Any]) -> StepOutcome: ...
    def observe(self) -> PublicUIState: ...
    def close(self) -> None: ...


class TrustedProbe(Protocol):
    """Read-only access used by the oracle only (never handed to a policy)."""

    def list_tasks(self, q: str, status: str) -> tuple[list[dict[str, Any]], dict[str, int]]: ...
    def snapshot(self) -> dict[str, Any]: ...
