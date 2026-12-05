"""Scenario manifests and the trusted controller.

A scenario has a *public* part (scenario id, data seed, episode seed) and a *sealed* part (the
active bug templates). The RL env only ever handles a ``SealedBugs`` object, which it passes to
the trusted controller without reading it. Splits other than train/validation fail closed
unless the evaluator explicitly unseals them.
"""

from __future__ import annotations

import hashlib
import random
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPLIT_DIR = ROOT / "configs" / "splits"
SPLITS = ("train", "validation", "sealed", "sealed2", "sealed3", "sealed4", "sealed5")
SPLIT_FILES = {"train": "train.yaml", "validation": "validation.yaml", "sealed": "sealed_eval.yaml",
               "sealed2": "sealed_v2.yaml", "sealed3": "sealed_v3.yaml", "sealed4": "sealed_v4.yaml",
               "sealed5": "sealed_v5.yaml"}
SEALED_SPLITS = frozenset({"sealed", "sealed2", "sealed3", "sealed4", "sealed5"})  # held out: only the evaluator may unseal these


class SealedSplitError(Exception):
    pass


@dataclass(frozen=True)
class PublicScenario:
    split: str
    scenario_public_id: str
    data_seed: int
    episode_seed: int


class SealedBugs:
    """Opaque holder. ``repr`` never reveals contents; only trusted code calls ``unseal``."""

    __slots__ = ("_ids",)

    def __init__(self, ids: tuple[str, ...]) -> None:
        self._ids = ids

    def __repr__(self) -> str:
        return "SealedBugs(<sealed>)"

    def unseal(self) -> tuple[str, ...]:
        return self._ids


@dataclass(frozen=True)
class Scenario:
    public: PublicScenario
    sealed: SealedBugs


def load_split(split: str, *, allow_sealed: bool = False) -> dict[str, Any]:
    if split not in SPLITS:
        raise SealedSplitError(f"unknown split {split!r}")
    if split in SEALED_SPLITS and not allow_sealed:
        raise SealedSplitError(f"{split} split requires the evaluator (allow_sealed=True)")
    data: dict[str, Any] = yaml.safe_load((SPLIT_DIR / SPLIT_FILES[split]).read_text())
    return data


def manifest_sha256(split: str) -> str:
    return hashlib.sha256((SPLIT_DIR / SPLIT_FILES[split]).read_bytes()).hexdigest()


def _rng(*parts: object) -> random.Random:
    h = hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(h[:16], 16))


class ScenarioSource(Protocol):
    def next(self) -> Scenario: ...


class TrainScenarioSource:
    """Infinite generator over the training bug pool (episodes differ by data seed and bug subset)."""

    def __init__(self, seed: int, split: str = "train") -> None:
        cfg = load_split(split)
        self.pool: list[str] = list(cfg["bug_pool"])
        self.k_min, self.k_max = cfg.get("bugs_per_episode", [2, 4])
        self.clean_fraction = float(cfg.get("clean_fraction", 0.0))
        self.split = split
        self.rng = _rng("train-source", seed)
        self.n = 0

    def next(self) -> Scenario:
        self.n += 1
        r = self.rng
        if r.random() < self.clean_fraction:
            bugs: tuple[str, ...] = ()
        else:
            bugs = tuple(sorted(r.sample(self.pool, r.randint(self.k_min, min(self.k_max, len(self.pool))))))
        pub = PublicScenario(self.split, f"{self.split}-gen-{self.n:06d}", r.randrange(1, 2**31), r.randrange(1, 2**31))
        return Scenario(pub, SealedBugs(bugs))


class FixedScenarioSource:
    """Cycles through a frozen manifest (validation / sealed evaluation)."""

    def __init__(self, split: str, *, allow_sealed: bool = False, limit: int | None = None) -> None:
        cfg = load_split(split, allow_sealed=allow_sealed)
        eps = cfg["episodes"][:limit] if limit else cfg["episodes"]
        self.items = [Scenario(PublicScenario(split, e["scenario_public_id"], int(e["data_seed"]), int(e["episode_seed"])),
                               SealedBugs(tuple(e["bugs"]))) for e in eps]
        self.i = 0

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self) -> Iterator[Scenario]:
        return iter(self.items)

    def next(self) -> Scenario:
        s = self.items[self.i % len(self.items)]
        self.i += 1
        return s


class ExplicitScenarios:
    """Scenario source for evaluators that always pass the scenario in ``reset(options=...)``."""

    def next(self) -> Scenario:
        raise RuntimeError("pass the scenario explicitly via env.reset(options={'scenario': ...})")


def generate_manifest(split: str, bug_pool: list[str], n: int, seed: int, k: tuple[int, int],
                      clean: int = 0) -> list[dict[str, Any]]:
    r = _rng("manifest", split, seed)
    eps = []
    for i in range(n):
        bugs = [] if i < clean else sorted(r.sample(bug_pool, r.randint(k[0], min(k[1], len(bug_pool)))))
        eps.append({"scenario_public_id": f"{split}-{i:03d}", "data_seed": r.randrange(1, 2**31),
                    "episode_seed": r.randrange(1, 2**31), "bugs": bugs})
    r.shuffle(eps)
    return eps


# ---------------------------------------------------------------------------- trusted control
class TrustedController(Protocol):
    def reset(self, scenario: Scenario) -> None: ...


class InProcessController:
    """Trusted controller for the fast adapter: installs mutations into the in-process app."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def reset(self, scenario: Scenario) -> None:
        from app.backend.mutation_engine import resolve  # trusted import, kept out of bugscout.rl

        ms = resolve(list(scenario.sealed.unseal()))
        p = scenario.public
        self.app.reset(p.scenario_public_id, p.data_seed, ms.backend_knobs, ms.frontend_knobs)
