"""Policies compared under identical observation/action APIs and budgets.

Every policy receives only the public observation vector and the public validity mask. None has
access to the bug catalog, scenario secrets or oracle results.
"""

from __future__ import annotations

import hashlib
import random
from collections import Counter
from pathlib import Path
from typing import Protocol

import numpy as np

from bugscout.rl.actions import N_ACTIONS, A
from bugscout.rl.observations import FEATURE_NAMES


class Policy(Protocol):
    name: str

    def reset(self, episode_seed: int) -> None: ...
    def act(self, obs: np.ndarray, mask: np.ndarray) -> int: ...


class RandomValidPolicy:
    name = "random"

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.rng = random.Random(seed)

    def reset(self, episode_seed: int) -> None:
        self.rng = random.Random(hash((self.seed, episode_seed)) & 0xFFFFFFFF)

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        return int(self.rng.choice(np.flatnonzero(mask).tolist()))


# A fixed manual QA checklist: create, edit, filter, search, bulk, delete, undo, reload.
CHECKLIST: list[A] = [
    A.CREATE_TASK_VALID, A.CREATE_TASK_EMPTY_TITLE, A.CLOSE_DIALOG, A.CREATE_TASK_LONG_TITLE, A.CLOSE_DIALOG,
    A.OPEN_TASK_FROM_VISIBLE_LIST, A.EDIT_TASK_TITLE,
    A.OPEN_NEXT_VISIBLE_TASK, A.SET_TASK_STATUS_NEXT,
    A.OPEN_NEXT_VISIBLE_TASK, A.SET_TASK_PRIORITY_HIGH,
    A.APPLY_STATUS_FILTER, A.SEARCH_CASE_VARIANT, A.OPEN_BOARD, A.SEARCH_WITH_WHITESPACE, A.OPEN_BOARD,
    A.BULK_UPDATE_TWO_TASKS,
    A.OPEN_TASK_FROM_VISIBLE_LIST, A.DUPLICATE_TASK,
    A.OPEN_TASK_FROM_VISIBLE_LIST, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE,
    A.RELOAD_AND_INSPECT,
]


class HeuristicPolicy:
    """Deterministic checklist. Skips items that are not currently valid; closes a stray dialog."""

    name = "heuristic"

    def __init__(self, seed: int = 0) -> None:
        self.i = 0

    def reset(self, episode_seed: int) -> None:
        self.i = 0

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        for _ in range(len(CHECKLIST)):
            a = CHECKLIST[self.i % len(CHECKLIST)]
            self.i += 1
            if mask[a]:
                return int(a)
            if mask[A.CLOSE_DIALOG] and a not in (A.EDIT_TASK_TITLE, A.SET_TASK_STATUS_NEXT, A.SET_TASK_PRIORITY_HIGH,
                                                  A.DUPLICATE_TASK, A.DELETE_TASK_WITH_CONFIRM):
                self.i -= 1
                return int(A.CLOSE_DIALOG)
        return int(A.OPEN_BOARD)


_BUCKET_FEATURES = [FEATURE_NAMES.index(n) for n in
                    ("modal_edit", "modal_create", "search_active", "can_undo", "n_visible",
                     *[f for f in FEATURE_NAMES if f.startswith("filter_")])]


class CoverageGuidedPolicy:
    """Pick the valid action least tried in the current public state bucket (episode counts), then
    least tried overall in this run; ties broken by a seeded RNG."""

    name = "coverage"

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        self.episode: Counter[tuple[object, ...]] = Counter()
        self.global_counts: Counter[int] = Counter()

    def reset(self, episode_seed: int) -> None:
        self.episode = Counter()
        self.rng = random.Random(hash((self.seed, episode_seed)) & 0xFFFFFFFF)

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        bucket = tuple(int(round(float(obs[i]) * 4)) for i in _BUCKET_FEATURES)
        valid = np.flatnonzero(mask).tolist()
        best = min(valid, key=lambda a: (self.episode[(bucket, a)], self.global_counts[a], self.rng.random()))
        self.episode[(bucket, best)] += 1
        self.global_counts[best] += 1
        return int(best)


class DQNPolicy:
    """Frozen SB3 DQN checkpoint, greedy (deterministic=True). Uses no mask: vanilla DQN learned
    to avoid invalid actions through the environment's penalty."""

    name = "dqn"

    def __init__(self, model_path: str) -> None:
        from stable_baselines3 import DQN

        self.model_path = model_path
        self.model = DQN.load(model_path, device="cpu")
        self.sha256 = hashlib.sha256(Path(model_path).read_bytes()).hexdigest()

    def reset(self, episode_seed: int) -> None:
        pass

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        a, _ = self.model.predict(obs, deterministic=True)
        return int(a)


def make_policy(name: str, *, seed: int = 0, model_path: str | None = None) -> Policy:
    if name == "random":
        return RandomValidPolicy(seed)
    if name == "heuristic":
        return HeuristicPolicy(seed)
    if name == "coverage":
        return CoverageGuidedPolicy(seed)
    if name == "dqn":
        if not model_path:
            raise ValueError("--model is required for the dqn policy")
        return DQNPolicy(model_path)
    raise ValueError(f"unknown policy {name}")


assert N_ACTIONS == 18
