"""Trusted episode harness: drives an executor through actions, runs the oracle, confirms
candidate findings by replay. The RL env wraps this and only forwards public observations to
the policy.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from bugscout.executors.base import ActionExecutor, PublicUIState, StepOutcome, TrustedProbe
from bugscout.oracle.findings import Oracle
from bugscout.oracle.invariants import Violation
from bugscout.rl.actions import ACTION_NAMES, A, make_params, valid_mask
from bugscout.scenarios import Scenario, TrustedController

# actions whose discrepancies are named using a trusted pre-image of the database
EDIT_WRITES = {A.EDIT_TASK_TITLE, A.SET_TASK_STATUS_NEXT, A.SET_TASK_PRIORITY_HIGH, A.UNDO_LAST_DELETE,
               A.BULK_UPDATE_TWO_TASKS}


@dataclass
class StepRecord:
    step_index: int
    action: int
    valid: bool
    params: dict[str, Any]
    outcome: StepOutcome | None
    violations: list[Violation] = field(default_factory=list)
    state_before: PublicUIState | None = None
    state_after: PublicUIState | None = None


class EpisodeRunner:
    def __init__(self, controller: TrustedController, executor: ActionExecutor, probe: TrustedProbe,
                 oracle: Oracle | None = None) -> None:
        self.controller = controller
        self.executor = executor
        self.probe = probe
        self.oracle = oracle or Oracle()
        self.scenario: Scenario | None = None
        self.state = PublicUIState()
        self.step_index = 0
        self.nav_index = -1
        self.actions: list[int] = []
        # passive extra checkers (e.g. the frozen rule-based observer): fed the same evidence as the
        # oracle, their violations go to ``on_extra``; they never affect scoring, state or resync
        self.extra_oracles: dict[str, Any] = {}
        self.confirming = False  # True while the evaluator replays prefixes to confirm findings
        self.on_extra: Callable[[str, int, str, dict[str, Any], list[Violation]], None] | None = None

    def reset(self, scenario: Scenario) -> PublicUIState:
        self.scenario = scenario
        self.controller.reset(scenario)
        self.state = self.executor.start_episode()
        self.oracle.reset(self.probe.snapshot())
        for o in self.extra_oracles.values():
            o.reset(self.probe.snapshot())
        self.step_index = 0
        self.nav_index = -1
        self.actions = []
        return self.state

    def mask(self) -> Any:
        return valid_mask(self.state, self.nav_index)

    def step(self, action: int) -> StepRecord:
        assert self.scenario is not None
        before = self.state
        valid = bool(self.mask()[action])
        rec = StepRecord(self.step_index, action, valid, {}, None, state_before=before)
        self.actions.append(action)
        if valid:
            params = make_params(action, before, self.scenario.public.episode_seed, self.step_index, self.nav_index)
            rec.params = params
            # trusted pre-image for single-task edits (used only to name a discrepancy, if one is seen)
            pre = self.probe.snapshot() if action in EDIT_WRITES else None
            outcome = self.executor.execute(action, params)
            rec.outcome = outcome
            if outcome.harness_error is None:
                self.state = self.executor.observe()
                if action in (A.OPEN_TASK_FROM_VISIBLE_LIST, A.OPEN_NEXT_VISIBLE_TASK):
                    self.nav_index = int(params["index"])
                elif action in (A.OPEN_BOARD, A.RELOAD_AND_INSPECT):
                    self.nav_index = -1
                rec.violations = self.oracle.check(ACTION_NAMES[action], params, self.state, outcome, self.probe, pre)
                for name, o in self.extra_oracles.items():
                    vs = o.check(ACTION_NAMES[action], params, self.state, outcome, self.probe, pre)
                    if vs and self.on_extra is not None and not self.confirming:
                        self.on_extra(name, self.step_index, ACTION_NAMES[action], params, vs)
        rec.state_after = self.state
        self.step_index += 1
        return rec


def replay_prefix(make_runner: Callable[[], EpisodeRunner], scenario: Scenario, actions: list[int],
                  close: bool = True) -> set[str] | None:
    """Fresh reset + replay; returns the fingerprints reported on the final step."""
    runner = make_runner()
    try:
        runner.reset(scenario)
        last: StepRecord | None = None
        for a in actions:
            last = runner.step(a)
            if last.outcome is not None and last.outcome.harness_error:
                return None
        return {v.fingerprint for v in last.violations} if last else set()
    except Exception:  # infrastructure failure during replay: unconfirmed, never a bug
        return None
    finally:
        if close:
            runner.executor.close()


def describe_step(rec: StepRecord) -> str:
    p = {k: v for k, v in rec.params.items() if k != "description"}
    return f"{rec.step_index:02d} {ACTION_NAMES[rec.action]}" + (f" {p}" if p else "") + ("" if rec.valid else " (invalid, no-op)")


def now_ms() -> float:
    return time.perf_counter() * 1000
