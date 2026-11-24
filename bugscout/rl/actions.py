"""The fixed 18-action semantic action space, validity masks and deterministic parameters.

Validity is computed from ``PublicUIState`` only. Parameters are drawn from an RNG seeded by
(episode seed, step index) and the *public* state, so replaying an action prefix from a reset
reproduces exactly the same UI interactions.
"""

from __future__ import annotations

import hashlib
import random
from enum import IntEnum
from typing import Any

import numpy as np

from bugscout.executors.base import STATUSES, PublicUIState

ACTION_SCHEMA_VERSION = 1


class A(IntEnum):
    OPEN_BOARD = 0
    OPEN_TASK_FROM_VISIBLE_LIST = 1
    OPEN_NEXT_VISIBLE_TASK = 2
    CLOSE_DIALOG = 3
    CREATE_TASK_VALID = 4
    CREATE_TASK_EMPTY_TITLE = 5
    CREATE_TASK_LONG_TITLE = 6
    EDIT_TASK_TITLE = 7
    SET_TASK_STATUS_NEXT = 8
    SET_TASK_PRIORITY_HIGH = 9
    DUPLICATE_TASK = 10
    DELETE_TASK_WITH_CONFIRM = 11
    UNDO_LAST_DELETE = 12
    SEARCH_CASE_VARIANT = 13
    SEARCH_WITH_WHITESPACE = 14
    APPLY_STATUS_FILTER = 15
    BULK_UPDATE_TWO_TASKS = 16
    RELOAD_AND_INSPECT = 17


N_ACTIONS = len(A)
ACTION_NAMES = [a.name for a in A]

# coarse categories used in observations / workflow coverage
CATEGORY = {
    A.OPEN_BOARD: 0, A.RELOAD_AND_INSPECT: 0,
    A.OPEN_TASK_FROM_VISIBLE_LIST: 1, A.OPEN_NEXT_VISIBLE_TASK: 1, A.CLOSE_DIALOG: 1,
    A.CREATE_TASK_VALID: 2, A.CREATE_TASK_EMPTY_TITLE: 2, A.CREATE_TASK_LONG_TITLE: 2,
    A.EDIT_TASK_TITLE: 3, A.SET_TASK_STATUS_NEXT: 3, A.SET_TASK_PRIORITY_HIGH: 3,
    A.DUPLICATE_TASK: 4, A.DELETE_TASK_WITH_CONFIRM: 4, A.UNDO_LAST_DELETE: 4,
    A.SEARCH_CASE_VARIANT: 5, A.SEARCH_WITH_WHITESPACE: 5, A.APPLY_STATUS_FILTER: 5,
    A.BULK_UPDATE_TWO_TASKS: 6,
}
N_CATEGORIES = 7
EDIT_ACTIONS = {A.EDIT_TASK_TITLE, A.SET_TASK_STATUS_NEXT, A.SET_TASK_PRIORITY_HIGH,
                A.DUPLICATE_TASK, A.DELETE_TASK_WITH_CONFIRM}

FILTER_CYCLE = ["BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE", "ALL"]

# Public synthetic test corpus (contains punctuation, quotes, Unicode, emoji).
CREATE_TITLES = [
    "Plain follow-up task", "Fix login, then deploy", 'Review "beta" feedback',
    "Emoji pass 🚀 launch", "Ünïcödé QA sweep", "Prepare sprint demo",
    'Ship v2, "final" cut', "Résumé template audit", "Write onboarding checklist",
]
EDIT_VARIANTS = ["suffix", "unicode", "punct", "blank", "toolong"]
LONG_LENGTHS = [160, 200, 201, 230]
ASSIGNEES = ["Ana Ruiz", "Ben Okafor", "Chen Wei", "Dara Novak", "Eli Haddad"]
TAG_POOL = ["qa", "frontend", "backend", "docs", "urgent"]


def next_status(s: str) -> str:
    return STATUSES[(STATUSES.index(s) + 1) % len(STATUSES)]


def next_filter(f: str | None) -> str:
    if f is None:
        return FILTER_CYCLE[0]
    return FILTER_CYCLE[(FILTER_CYCLE.index(f) + 1) % len(FILTER_CYCLE)]


def long_title(n: int) -> str:
    unit = "Quarterly-roadmap-alignment-"
    return (unit * (n // len(unit) + 1))[:n]


def valid_mask(s: PublicUIState, nav_index: int = -1) -> np.ndarray:
    m = np.zeros(N_ACTIONS, dtype=bool)
    n = len(s.cards)
    no_modal = s.modal is None
    edit = s.modal == "edit" and s.card(s.modal_task_id) is not None
    m[A.OPEN_BOARD] = True
    m[A.OPEN_TASK_FROM_VISIBLE_LIST] = no_modal and n > 0
    m[A.OPEN_NEXT_VISIBLE_TASK] = n > 0 and s.modal != "create"
    m[A.CLOSE_DIALOG] = not no_modal
    m[A.CREATE_TASK_VALID] = no_modal
    m[A.CREATE_TASK_EMPTY_TITLE] = no_modal
    m[A.CREATE_TASK_LONG_TITLE] = no_modal
    for a in EDIT_ACTIONS:
        m[a] = edit
    m[A.UNDO_LAST_DELETE] = no_modal and s.can_undo
    m[A.SEARCH_CASE_VARIANT] = no_modal and n > 0
    m[A.SEARCH_WITH_WHITESPACE] = no_modal and n > 0
    m[A.APPLY_STATUS_FILTER] = no_modal
    m[A.BULK_UPDATE_TWO_TASKS] = no_modal and n >= 2
    m[A.RELOAD_AND_INSPECT] = True
    return m


def _rng(episode_seed: int, step: int) -> random.Random:
    h = hashlib.sha256(f"params:{episode_seed}:{step}".encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def _search_word(title: str) -> str | None:
    words = [w for w in title.split() if len(w) >= 3 and any(ch.isalpha() for ch in w)]
    return max(words, key=len) if words else None


def make_params(action: int, s: PublicUIState, episode_seed: int, step: int, nav_index: int) -> dict[str, Any]:
    """Resolve concrete UI parameters for a (valid) action from public state only."""
    r = _rng(episode_seed, step)
    a = A(action)
    if a == A.OPEN_TASK_FROM_VISIBLE_LIST:
        return {"index": 0, "task_id": s.cards[0].id}
    if a == A.OPEN_NEXT_VISIBLE_TASK:
        idx = (nav_index + 1) % len(s.cards)
        return {"index": idx, "task_id": s.cards[idx].id}
    if a == A.CREATE_TASK_VALID:
        due = f"2026-{r.randint(3, 9):02d}-{r.randint(1, 28):02d}"
        return {"title": r.choice(CREATE_TITLES), "assignee": r.choice(ASSIGNEES), "due_date": due,
                "tags": r.sample(TAG_POOL, 2), "description": "Created by BugScout"}
    if a == A.CREATE_TASK_EMPTY_TITLE:
        return {"title": r.choice(["   ", " ", "    "]), "assignee": r.choice(ASSIGNEES),
                "due_date": "", "tags": [], "description": ""}
    if a == A.CREATE_TASK_LONG_TITLE:
        return {"title": long_title(r.choice(LONG_LENGTHS)), "assignee": r.choice(ASSIGNEES),
                "due_date": "", "tags": ["qa"], "description": ""}
    if a == A.EDIT_TASK_TITLE:
        card = s.card(s.modal_task_id)
        base = card.title if card else ""
        v = r.choice(EDIT_VARIANTS)
        title = {
            "suffix": (base.strip()[:192] + " (rev)") if base.strip() else "Revised task",
            "unicode": "Ünïcödé review ✓",
            "punct": 'Notes, "quoted" & more',
            "blank": "   ",
            "toolong": long_title(201),
        }[v]
        return {"task_id": s.modal_task_id, "title": title}
    if a == A.SET_TASK_STATUS_NEXT:
        card = s.card(s.modal_task_id)
        return {"task_id": s.modal_task_id, "status": next_status(card.status if card else "BACKLOG")}
    if a == A.SET_TASK_PRIORITY_HIGH:
        return {"task_id": s.modal_task_id, "priority": "HIGH"}
    if a in (A.DUPLICATE_TASK, A.DELETE_TASK_WITH_CONFIRM):
        return {"task_id": s.modal_task_id}
    if a in (A.SEARCH_CASE_VARIANT, A.SEARCH_WITH_WHITESPACE):
        order = list(s.cards)
        r.shuffle(order)
        word = None
        for c in order:
            word = _search_word(c.title)
            if word:
                break
        word = word or "task"
        if a == A.SEARCH_CASE_VARIANT:
            q = word.swapcase() if word.swapcase() != word else word.upper()
        else:
            q = "  " + word + "  "
        return {"q": q}
    if a == A.APPLY_STATUS_FILTER:
        return {"filter": next_filter(s.filter)}
    if a == A.BULK_UPDATE_TWO_TASKS:
        picks = r.sample(range(len(s.cards)), 2)
        return {"ids": [s.cards[i].id for i in picks], "status": r.choice(list(STATUSES))}
    return {}
