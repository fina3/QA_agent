"""Fast-vs-browser adapter parity: same scenario + same action sequence -> compare the public UI
state (and the observation vector) after every step. Mismatches are classified, never hidden."""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from bugscout.executors.base import PublicUIState
from bugscout.harness import EpisodeRunner
from bugscout.rl.actions import ACTION_NAMES, N_ACTIONS
from bugscout.rl.observations import PublicHistory, build_observation
from bugscout.scenarios import PublicScenario, Scenario, SealedBugs

# Behaviour the fast adapter does not model; differences confined to these are "documented".
BROWSER_ONLY_FINGERPRINTS = {"layout.card-title-overflow", "keyboard.escape-closes-dialog"}


@dataclass
class ParityStep:
    step: int
    action: str
    state_equal: bool
    obs_equal: bool
    fast_fps: list[str]
    browser_fps: list[str]
    diff: str = ""


@dataclass
class ParityReport:
    sequences: int = 0
    steps: int = 0
    state_mismatches: int = 0
    obs_mismatches: int = 0
    fingerprint_mismatches_domain: int = 0
    fingerprint_mismatches_browser_only: int = 0
    harness_errors: int = 0
    examples: list[dict[str, Any]] = field(default_factory=list)

    def ok(self, tolerance: float = 0.0) -> bool:
        return self.steps > 0 and (self.state_mismatches + self.fingerprint_mismatches_domain) / self.steps <= tolerance

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def _diff(a: PublicUIState, b: PublicUIState) -> str:
    ja, jb = a.to_json(), b.to_json()
    keys = [k for k in ja if ja[k] != jb[k]]
    return json.dumps({k: {"fast": ja[k], "browser": jb[k]} for k in keys}, ensure_ascii=False)[:800]


def random_sequences(n: int, length: int, seed: int) -> list[list[int]]:
    r = random.Random(seed)
    return [[r.randrange(N_ACTIONS) for _ in range(length)] for _ in range(n)]


def run_parity(fast: EpisodeRunner, browser: EpisodeRunner, scenarios: list[Scenario],
               sequences: list[list[int]]) -> ParityReport:
    rep = ParityReport()
    for sc, seq in zip(scenarios, sequences, strict=True):
        rep.sequences += 1
        fast.reset(sc)
        browser.reset(sc)
        hf, hb = PublicHistory(), PublicHistory()
        for a in seq:
            # Invalid actions are no-ops in both adapters; to exercise more UI, remap them to a valid
            # one using the fast adapter's public mask (identical by construction when states agree).
            mask = fast.mask()
            if not mask[a]:
                a = int(np.flatnonzero(mask)[a % int(mask.sum())])
            rf, rb = fast.step(a), browser.step(a)
            rep.steps += 1
            if rb.outcome is not None and rb.outcome.harness_error:
                rep.harness_errors += 1
                rep.examples.append({"scenario": sc.public.scenario_public_id, "step": rf.step_index,
                                     "action": ACTION_NAMES[a], "harness_error": rb.outcome.harness_error})
                break
            for h, r in ((hf, rf), (hb, rb)):
                h.step += 1
                h.last_action, h.last_valid = a, r.valid
            sa, sb = rf.state_after, rb.state_after
            assert sa is not None and sb is not None
            st_eq = sa == sb
            ob_eq = bool(np.array_equal(build_observation(sa, hf), build_observation(sb, hb)))
            ff = sorted(v.fingerprint for v in rf.violations)
            bf = sorted(v.fingerprint for v in rb.violations)
            fp_diff = set(ff) ^ set(bf)
            if not st_eq:
                rep.state_mismatches += 1
            if not ob_eq:
                rep.obs_mismatches += 1
            if fp_diff - BROWSER_ONLY_FINGERPRINTS:
                rep.fingerprint_mismatches_domain += 1
            elif fp_diff:
                rep.fingerprint_mismatches_browser_only += 1
                if len(rep.examples) < 20:
                    rep.examples.append({"scenario": sc.public.scenario_public_id, "browser_only": sorted(fp_diff),
                                         "step": rf.step_index, "action": ACTION_NAMES[a]})
            if (not st_eq or fp_diff - BROWSER_ONLY_FINGERPRINTS) and len(rep.examples) < 20:
                rep.examples.append({"scenario": sc.public.scenario_public_id, "bugs": "sealed",
                                     "step": rf.step_index, "action": ACTION_NAMES[a], "fast_fps": ff,
                                     "browser_fps": bf, "diff": _diff(sa, sb) if not st_eq else ""})
            if not st_eq:
                break  # states diverged; later steps are not comparable
    return rep


def parity_scenarios(n: int, seed: int, bug_sets: list[tuple[str, ...]]) -> list[Scenario]:
    r = random.Random(seed)
    return [Scenario(PublicScenario("parity", f"parity-{i:03d}", r.randrange(1, 2**31), r.randrange(1, 2**31)),
                     SealedBugs(bug_sets[i % len(bug_sets)])) for i in range(n)]
