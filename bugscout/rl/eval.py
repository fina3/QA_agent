"""Paired evaluation of policies on a fixed scenario manifest.

Writes, per run directory:
  steps.jsonl     per-step events (public + reward components; no secrets)
  findings.jsonl  oracle findings with evidence pointers
  episodes.jsonl  per-episode summary, *including trusted scoring* (active bug ids, root causes)
  manifest.json   reproducibility metadata
Scoring maps verified fingerprints to injected bug templates after the episode, in the trusted
evaluator. Policies never see any of it.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bugscout.rl.env import BugScoutEnv
from bugscout.rl.policies import Policy
from bugscout.scenarios import Scenario
from bugscout.telemetry.logging import RunWriter, utc_now


def load_scoring_catalog() -> tuple[dict[str, str], dict[str, dict[str, Any]]]:
    """Trusted: fingerprint -> bug template, plus catalog metadata."""
    from app.backend.mutation_engine import load_catalog

    cat = load_catalog()
    return {fp: b for b, m in cat.items() for fp in m["fingerprints"]}, cat


def score_episode(executor_kind: str, active: tuple[str, ...], findings: list[dict[str, Any]],
                  fp2bug: dict[str, str], catalog: dict[str, dict[str, Any]]) -> dict[str, Any]:
    verified = sorted({f["fingerprint"] for f in findings if f["oracle_status"] == "verified"})
    root_causes = sorted({fp2bug[fp] for fp in verified if fp2bug.get(fp) in active})
    unmapped = sorted(fp for fp in verified if fp2bug.get(fp) not in active)
    detectable = sorted(b for b in active if executor_kind in catalog[b]["detectable_in"])
    first_step = {}
    for f in findings:
        b = fp2bug.get(f["fingerprint"])
        if f["oracle_status"] == "verified" and b in active and b not in first_step:
            first_step[b] = f["step_index"] + 1
    return {
        "active_bugs": list(active), "detectable_bugs": detectable, "verified_fingerprints": verified,
        "root_causes": root_causes, "unmapped_verified": unmapped,
        "unverified_reports": sum(1 for f in findings if f["oracle_status"] != "verified"),
        "total_reports": len(findings), "actions_to_find": first_step,
    }


def run_episode(env: BugScoutEnv, policy: Policy, scenario: Scenario, writer: RunWriter | None,
                policy_name: str, checkpoint_sha256: str | None, trace_dir: Path | None = None) -> dict[str, Any]:
    t0 = time.monotonic()
    obs, info = env.reset(options={"scenario": scenario})
    policy.reset(scenario.public.episode_seed)
    done = False
    total_reward = 0.0
    valid_actions = 0
    while not done:
        a = policy.act(obs, env.action_masks())
        obs, r, term, trunc, info = env.step(a)
        total_reward += r
        valid_actions += int(info["valid"])
        done = term or trunc
    ex = env.runner.executor
    trace_path = None
    if hasattr(ex, "end_episode"):
        want = trace_dir is not None and (env.findings or info.get("harness_error"))
        trace_path = str(trace_dir / f"{env.episode_id}.zip") if want and trace_dir else None
        ex.end_episode(trace_path)
    findings = env.finalize_episode()
    for f in findings:
        f.trace_path = trace_path
    rec = {
        "episode_id": env.episode_id, "scenario_public_id": scenario.public.scenario_public_id,
        "split": scenario.public.split, "policy_name": policy_name, "checkpoint_sha256": checkpoint_sha256,
        "executor": ex.kind, "actions": len(env.step_events), "valid_actions": valid_actions,
        "return": round(total_reward, 4), "workflows_covered": len(env.hist.workflows),
        "distinct_actions": len(env.hist.actions_used), "wall_clock_s": round(time.monotonic() - t0, 3),
        "harness_error": info.get("harness_error"), "finished_at": utc_now(),
        "steps_to_reproduce": env.render().splitlines(),
    }
    if writer is not None:
        for e in env.step_events:
            writer.append("steps.jsonl", {"run_id": env.config.run_id, "policy_name": policy_name,
                                          "checkpoint_sha256": checkpoint_sha256, **e})
        for f in findings:
            writer.append("findings.jsonl", {**f.to_json(), "policy_name": policy_name})
    rec["findings"] = [f.to_json() for f in findings]
    return rec


def evaluate(env: BugScoutEnv, policies: dict[str, Callable[[], Policy]], scenarios: list[Scenario],
             writer: RunWriter, *, order_seed: int = 0, checkpoint_sha256: str | None = None,
             trace_dir: Path | None = None, progress: Callable[[str], None] | None = None) -> list[dict[str, Any]]:
    """Every policy runs every scenario (paired). Execution order is shuffled per scenario so that
    infrastructure drift does not line up with one method."""
    import random

    fp2bug, catalog = load_scoring_catalog()
    r = random.Random(order_seed)
    built = {name: mk() for name, mk in policies.items()}
    out: list[dict[str, Any]] = []
    for i, sc in enumerate(scenarios):
        names = list(built)
        r.shuffle(names)
        for name in names:
            rec = run_episode(env, built[name], sc, writer, name,
                              checkpoint_sha256 if name == "dqn" else None, trace_dir)
            rec.update(score_episode(rec["executor"], sc.sealed.unseal(), rec.pop("findings"), fp2bug, catalog))
            writer.append("episodes.jsonl", rec)
            out.append(rec)
            if progress:
                progress(f"[{i + 1}/{len(scenarios)}] {name:9s} {sc.public.scenario_public_id} "
                         f"root_causes={rec['root_causes']} unmapped={rec['unmapped_verified']}")
    return out
