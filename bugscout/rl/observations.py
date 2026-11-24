"""Fixed-length float32 observation in [0, 1] built only from ``PublicUIState`` + public episode
history. Same extractor for fast and browser adapters."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from bugscout.executors.base import STATUSES, PublicUIState
from bugscout.rl.actions import CATEGORY, FILTER_CYCLE, N_ACTIONS, N_CATEGORIES, A

OBS_SCHEMA_VERSION = 2  # v2: per-action 'tried this episode' flags; last action as category one-hot


@dataclass
class PublicHistory:
    """Episode bookkeeping derived from the agent's own actions and public UI changes."""

    max_steps: int = 35
    step: int = 0
    nav_index: int = -1
    last_action: int = -1
    recent: list[int] = field(default_factory=list)       # last valid actions
    last_valid: bool = True
    last_changed: bool = False
    reload_changed: bool = False
    consecutive_invalid: int = 0
    noop_streak: int = 0
    actions_used: set[int] = field(default_factory=set)
    categories_used: set[int] = field(default_factory=set)
    workflows: set[tuple[int, int]] = field(default_factory=set)
    buckets: set[tuple[object, ...]] = field(default_factory=set)


def _special(title: str) -> bool:
    return any(ch in title for ch in ',"') or any(ord(ch) > 127 for ch in title)


FEATURE_NAMES: list[str] = (
    ["n_visible", *[f"col_{s.lower()}" for s in STATUSES], "badge_total"]
    + ["modal_edit", "modal_create", "modal_error", "search_active", "search_has_whitespace"]
    + [f"filter_{f.lower()}" for f in FILTER_CYCLE]
    + [f"cur_status_{s.lower()}" for s in STATUSES] + ["cur_prio_low", "cur_prio_med", "cur_prio_high",
                                                       "cur_title_len", "cur_has_tags", "cur_has_due"]
    + ["nav_index", "can_undo", "any_high_visible", "any_special_title", "any_duplicate_title"]
    + [f"tried_{a.name.lower()}" for a in A]
    + [f"last_cat_{k}" for k in range(N_CATEGORIES)]
    + ["last_valid", "last_changed_ui", "toast_success", "toast_error", "reload_changed"]
    + ["frac_actions_tried", "frac_categories_tried", "episode_progress", "consecutive_invalid"]
    + [f"prev{k}_category" for k in (1, 2)]
)
OBS_DIM = len(FEATURE_NAMES)


def build_observation(s: PublicUIState, h: PublicHistory) -> np.ndarray:
    v: list[float] = []
    n = len(s.cards)
    per_col = [sum(1 for c in s.cards if c.status == st) for st in STATUSES]
    v += [min(n, 20) / 20, *[min(x, 10) / 10 for x in per_col], min(sum(s.counts), 30) / 30]
    v += [float(s.modal == "edit"), float(s.modal == "create"), float(s.modal_error), float(bool(s.search)),
          float(s.search != s.search.strip())]
    v += [float(s.filter == f) for f in FILTER_CYCLE]
    cur = s.card(s.modal_task_id) if s.modal == "edit" else None
    v += [float(cur is not None and cur.status == st) for st in STATUSES]
    v += [float(cur is not None and cur.priority == p) for p in ("LOW", "MEDIUM", "HIGH")]
    v += [min(len(cur.title), 240) / 240 if cur else 0.0, float(bool(cur and cur.tags)), float(bool(cur and cur.due_date))]
    titles = [c.title for c in s.cards]
    v += [max(h.nav_index + 1, 0) / max(n, 1) if n else 0.0, float(s.can_undo),
          float(any(c.priority == "HIGH" for c in s.cards)), float(any(_special(t) for t in titles)),
          float(len(set(titles)) < len(titles))]
    v += [float(a in h.actions_used) for a in range(N_ACTIONS)]
    last_cat = CATEGORY[A(h.last_action)] if h.last_action >= 0 else -1
    v += [float(last_cat == k) for k in range(N_CATEGORIES)]
    v += [float(h.last_valid), float(h.last_changed), float(s.toast_kind == "success"), float(s.toast_kind == "error"),
          float(h.reload_changed)]
    v += [len(h.actions_used) / N_ACTIONS, len(h.categories_used) / N_CATEGORIES, min(h.step / h.max_steps, 1.0),
          min(h.consecutive_invalid, 3) / 3]
    prev = [CATEGORY[A(a)] for a in h.recent[-3:-1]]
    while len(prev) < 2:
        prev.insert(0, -1)
    v += [(p + 1) / N_CATEGORIES for p in prev]
    arr = np.asarray(v, dtype=np.float32)
    assert arr.shape == (OBS_DIM,), (arr.shape, OBS_DIM)
    return np.clip(np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)


def state_bucket(s: PublicUIState) -> tuple[object, ...]:
    return (s.modal, s.filter is not None, bool(s.search), min(len(s.cards), 12) // 4, s.can_undo)
