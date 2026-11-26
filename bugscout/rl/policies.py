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


# ------------------------------------------------------------------ search-based exploration
# Public app state = every observation feature *before* the per-action "tried" flags (UI layout,
# dialog, filter/search, focused task fields, undo availability). History features are excluded so
# that the same screen reached twice maps to the same graph node.
_STATE_END = FEATURE_NAMES.index("tried_open_board")
_CHANGED = FEATURE_NAMES.index("last_changed_ui")


def public_state_key(obs: np.ndarray) -> bytes:
    return bytes(np.round(obs[:_STATE_END] * 20).astype(np.uint8).tolist())


class StateGraphExplorer:
    """Online state-graph exploration (GUI fuzzing) over the public observation.

    Within an episode it builds a graph: node = public state key, edge = (state, action) -> next
    state. Each step it scores the valid actions by
      * (state, action) novelty: edges never taken from this screen come first;
      * sequence novelty: action pairs and triples (prev2, prev1, a) not yet tried, so that
        multi-step interactions (e.g. X then Y on the same task) get explored systematically;
      * frontier pull: optimism for untaken edges; for a known edge, the share of its successor's
        actions not yet tried;
      * depth-first chaining: repeat the previous action while it keeps landing on new screens
        (e.g. cycling a control through all its values);
      * a penalty for edges that previously changed nothing on screen.
    Ties are broken by a seeded RNG. No learning, no access to anything but obs + mask."""

    name = "explore"
    # Weights frozen 2026-11-24 after tuning on train/validation only (W_CHAIN > 0 hurt both).
    W_EDGE, W_PAIR, W_TRIPLE, W_FRONTIER, W_GLOBAL, W_NOOP, W_CHAIN = 3.0, 1.0, 0.5, 0.5, 0.25, 2.0, 0.0

    def __init__(self, seed: int = 0) -> None:
        self.seed = seed
        self.reset(0)

    def reset(self, episode_seed: int) -> None:
        self.rng = random.Random(hash((self.seed, 9001, episode_seed)) & 0xFFFFFFFF)
        self.edge: Counter[tuple[bytes, int]] = Counter()
        self.succ: dict[tuple[bytes, int], bytes] = {}
        self.noop: Counter[tuple[bytes, int]] = Counter()
        self.tried_in: dict[bytes, set[int]] = {}
        self.valid_in: dict[bytes, int] = {}
        self.pairs: Counter[tuple[int, int]] = Counter()
        self.triples: Counter[tuple[int, int, int]] = Counter()
        self.global_counts: Counter[int] = Counter()
        self.prev: list[int] = []
        self.prev_state: bytes | None = None
        self.visits: Counter[bytes] = Counter()
        self.fresh = False  # the last action landed on a never-seen screen

    # bookkeeping shared with the hybrid (which feeds checklist steps through ``observe``)
    def _record_arrival(self, obs: np.ndarray, mask: np.ndarray) -> bytes:
        s = public_state_key(obs)
        self.valid_in[s] = int(mask.sum())
        self.fresh = self.visits[s] == 0
        self.visits[s] += 1
        if self.prev_state is not None and self.prev:
            e = (self.prev_state, self.prev[-1])
            self.succ[e] = s
            if obs[_CHANGED] < 0.5:
                self.noop[e] += 1
        return s

    def _record_action(self, s: bytes, a: int) -> None:
        self.edge[(s, a)] += 1
        self.tried_in.setdefault(s, set()).add(a)
        p1 = self.prev[-1] if self.prev else -1
        p2 = self.prev[-2] if len(self.prev) > 1 else -1
        self.pairs[(p1, a)] += 1
        self.triples[(p2, p1, a)] += 1
        self.global_counts[a] += 1
        self.prev.append(a)
        self.prev_state = s

    def observe(self, obs: np.ndarray, mask: np.ndarray, a: int) -> None:
        self._record_action(self._record_arrival(obs, mask), a)

    def _score(self, s: bytes, a: int) -> float:
        p1 = self.prev[-1] if self.prev else -1
        p2 = self.prev[-2] if len(self.prev) > 1 else -1
        sc = self.W_EDGE / (1 + self.edge[(s, a)])
        sc += self.W_PAIR / (1 + self.pairs[(p1, a)]) + self.W_TRIPLE / (1 + self.triples[(p2, p1, a)])
        nxt = self.succ.get((s, a))
        if nxt is None:
            sc += self.W_FRONTIER  # optimism: an untaken edge may lead to an unseen screen
        else:
            untried = self.valid_in.get(nxt, N_ACTIONS) - len(self.tried_in.get(nxt, ()))
            sc += self.W_FRONTIER * max(untried, 0) / max(self.valid_in.get(nxt, N_ACTIONS), 1)
        sc += self.W_GLOBAL / (1 + self.global_counts[a])
        if self.fresh and a == p1:
            sc += self.W_CHAIN  # depth-first: keep following an action while it keeps revealing new screens
        sc -= self.W_NOOP * self.noop[(s, a)]
        return sc

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        s = self._record_arrival(obs, mask)
        valid = np.flatnonzero(mask).tolist()
        best = max(valid, key=lambda a: (self._score(s, a), self.rng.random()))
        self._record_action(s, best)
        return int(best)


class HybridPolicy:
    """Run the manual checklist once, then spend the remaining budget on state-graph exploration.
    The explorer watches the checklist phase, so it starts from what the checklist already tried."""

    name = "hybrid"

    def __init__(self, seed: int = 0) -> None:
        self.checklist = HeuristicPolicy(seed)
        self.explorer = StateGraphExplorer(seed)

    def reset(self, episode_seed: int) -> None:
        self.checklist.reset(episode_seed)
        self.explorer.reset(episode_seed)

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        if self.checklist.i < len(CHECKLIST):
            a = self.checklist.act(obs, mask)
            self.explorer.observe(obs, mask, a)
            return a
        return self.explorer.act(obs, mask)


class ModelPredictor:
    """Greedy action from a trained SB3 / sb3-contrib model. MaskablePPO receives the public validity
    mask (like the baselines); RecurrentPPO carries its LSTM state through the episode."""

    def __init__(self, model: object, algo: str) -> None:
        self.model, self.algo = model, algo
        self.reset()

    def reset(self) -> None:
        self.state: object = None
        self.start = True

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        m = self.model
        if self.algo == "ppo":
            a, _ = m.predict(obs, action_masks=mask, deterministic=True)  # type: ignore[attr-defined]
        elif self.algo == "rppo":
            a, self.state = m.predict(obs, state=self.state, episode_start=np.array([self.start]),  # type: ignore[attr-defined]
                                      deterministic=True)
        else:
            a, _ = m.predict(obs, deterministic=True)  # type: ignore[attr-defined]
        self.start = False
        return int(a)


class PPOPolicy:
    """Frozen MaskablePPO ("ppo") or RecurrentPPO ("rppo") checkpoint, greedy."""

    def __init__(self, model_path: str, algo: str) -> None:
        from sb3_contrib import MaskablePPO, RecurrentPPO

        self.name = algo
        cls = MaskablePPO if algo == "ppo" else RecurrentPPO
        self.model_path = model_path
        self.sha256 = hashlib.sha256(Path(model_path).read_bytes()).hexdigest()
        self.pred = ModelPredictor(cls.load(model_path, device="cpu"), algo)

    def reset(self, episode_seed: int) -> None:
        self.pred.reset()

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        return self.pred.act(obs, mask)


class TemperatureSampler:
    """DRIFT-Sampler (Harries et al., NeurIPS 2019 DRL workshop, sec 3.2): sample a ~
    Softmax(score(s, a) / m) over the *valid* actions instead of acting greedily. Scores are the
    model's Q-values (DQN) or policy logits (MaskablePPO), standardised over the valid actions so one
    temperature grid fits both. m -> 0 recovers greedy; m -> inf approaches random-valid.
    Unlike the greedy DQNPolicy, the sampler applies the public validity mask."""

    def __init__(self, model_path: str, algo: str, temperature: float, seed: int = 0, name: str | None = None) -> None:
        if algo not in ("dqn", "ppo"):
            raise ValueError("TemperatureSampler supports dqn and ppo (MaskablePPO)")
        self.algo, self.m, self.seed = algo, float(temperature), seed
        self.name = name or f"{algo}@{temperature:g}"
        self.model_path = model_path
        self.sha256 = hashlib.sha256(Path(model_path).read_bytes()).hexdigest()
        if algo == "dqn":
            from stable_baselines3 import DQN

            self.model = DQN.load(model_path, device="cpu")
        else:
            from sb3_contrib import MaskablePPO

            self.model = MaskablePPO.load(model_path, device="cpu")
        self.reset(0)

    def reset(self, episode_seed: int) -> None:
        self.rng = np.random.default_rng([self.seed, 31337, int(episode_seed) & 0xFFFFFFFF])

    def scores(self, obs: np.ndarray, mask: np.ndarray) -> np.ndarray:
        import torch

        with torch.no_grad():
            t = torch.as_tensor(obs, dtype=torch.float32).unsqueeze(0)
            if self.algo == "dqn":
                return self.model.q_net(t)[0].numpy().astype(np.float64)  # type: ignore[attr-defined]
            dist = self.model.policy.get_distribution(t, action_masks=mask[None])  # type: ignore[attr-defined]
            return dist.distribution.logits[0].numpy().astype(np.float64)

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        valid = np.flatnonzero(mask)
        q = self.scores(obs, mask)[valid]
        z = (q - q.mean()) / (q.std() + 1e-8)
        logits = z / self.m
        p = np.exp(logits - logits.max())
        return int(valid[self.rng.choice(len(valid), p=p / p.sum())])


def make_policy(name: str, *, seed: int = 0, model_path: str | None = None) -> Policy:
    if name == "random":
        return RandomValidPolicy(seed)
    if name == "heuristic":
        return HeuristicPolicy(seed)
    if name == "coverage":
        return CoverageGuidedPolicy(seed)
    if name == "explore":
        return StateGraphExplorer(seed)
    if name == "hybrid":
        return HybridPolicy(seed)
    if name in ("ppo", "rppo", "ppo_cur", "ppo_cur_nobug"):  # ppo_cur*: MaskablePPO trained with curiosity
        if not model_path:
            raise ValueError(f"a model path is required for the {name} policy")
        return PPOPolicy(model_path, "rppo" if name == "rppo" else "ppo")
    if name == "dqn":
        if not model_path:
            raise ValueError("--model is required for the dqn policy")
        return DQNPolicy(model_path)
    raise ValueError(f"unknown policy {name}")


assert N_ACTIONS == 18
