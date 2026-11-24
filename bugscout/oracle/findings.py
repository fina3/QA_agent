"""Oracle facade, finding records and replay-based confirmation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

from bugscout.executors.base import PublicUIState, StepOutcome, TrustedProbe

from .contracts import contract_for
from .invariants import Violation, diagnose
from .reference_model import ReferenceModel


@dataclass
class Finding:
    finding_id: str
    run_id: str
    episode_id: str
    fingerprint: str
    family: str
    summary: str
    severity: str
    step_index: int
    steps_to_reproduce: list[str]
    expected: str
    actual: str
    oracle_status: str = "candidate"           # candidate | verified | unconfirmed
    reproduction_attempts: int = 0
    reproduction_successes: int = 0
    screenshot_path: str | None = None
    trace_path: str | None = None
    executor: str = "fast"
    environment_version: str = ""
    task_ids: list[int] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


class Oracle:
    """Trusted. Holds the reference model; sees public observations and read-only probes."""

    def __init__(self) -> None:
        self.ref: ReferenceModel | None = None

    def reset(self, snapshot: dict[str, Any]) -> None:
        self.ref = ReferenceModel(snapshot)

    def check(self, action: str, params: dict[str, Any], obs: PublicUIState, outcome: StepOutcome,
              probe: TrustedProbe, pre_snapshot: dict[str, Any] | None = None) -> list[Violation]:
        assert self.ref is not None
        exp = self.ref.apply(action, params)
        violations, mismatch = diagnose(action, params, exp, self.ref, obs, outcome, probe, pre_snapshot)
        if mismatch or violations:
            self._resync(obs, probe)
        return violations

    def _resync(self, obs: PublicUIState, probe: TrustedProbe) -> None:
        """After a discrepancy, adopt the actual state so one root cause does not cascade."""
        assert self.ref is not None
        self.ref.server.load(probe.snapshot(), provenance="resync")
        c = self.ref.client
        c.tasks = [{"id": x.id, "title": x.title, "status": x.status, "priority": x.priority, "assignee": x.assignee,
                    "due_date": x.due_date, "tags": list(x.tags)} for x in obs.cards]
        c.counts = dict(zip(("BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE"), obs.counts, strict=True))
        c.search, c.filter, c.modal, c.modal_task_id = obs.search, obs.filter, obs.modal, obs.modal_task_id
        c.modal_error, c.toast_kind, c.can_undo = obs.modal_error, obs.toast_kind, obs.can_undo
        if obs.modal != "edit":
            c.original, c.draft = {}, {}


def make_finding(v: Violation, *, finding_id: str, run_id: str, episode_id: str, step: int,
                 steps: list[str], executor: str, env_version: str) -> Finding:
    c = contract_for(v.fingerprint)
    return Finding(
        finding_id=finding_id, run_id=run_id, episode_id=episode_id, fingerprint=v.fingerprint,
        family=c.family, summary=v.summary, severity=c.severity, step_index=step,
        steps_to_reproduce=steps, expected=c.expected + (f" ({v.expected})" if v.expected else ""),
        actual=v.actual, executor=executor, environment_version=env_version, task_ids=list(v.task_ids),
    )


# A replayer re-runs an action prefix from a fresh reset of the same scenario and returns the
# set of fingerprints the oracle reported at the final step (None on harness failure).
Replayer = Callable[[list[int], int], "set[str] | None"]
