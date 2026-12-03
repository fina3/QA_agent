"""Metrics and paired uncertainty from episodes.jsonl (independent of reward values)."""

from __future__ import annotations

import random
import statistics
from collections import defaultdict
from typing import Any


def _sum(eps: list[dict[str, Any]], key: str) -> float:
    return float(sum(len(e[key]) if isinstance(e[key], list) else e[key] for e in eps))


def policy_metrics(eps: list[dict[str, Any]]) -> dict[str, Any]:
    eps = [e for e in eps if not e.get("harness_error")]
    if not eps:
        return {"episodes": 0}
    actions = _sum(eps, "actions")
    rc = _sum(eps, "root_causes")
    detectable = _sum(eps, "detectable_bugs")
    reports = _sum(eps, "total_reports")
    firsts = [s for e in eps for s in e["actions_to_find"].values()]
    found_templates = sorted({b for e in eps for b in e["root_causes"]})
    per_bug: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for e in eps:
        for b in e["detectable_bugs"]:
            per_bug[b][1] += 1
            per_bug[b][0] += int(b in e["root_causes"])
    return {
        "episodes": len(eps),
        "total_actions": int(actions),
        "unique_root_causes": int(rc),
        "verified_unique_defects_per_100_actions": round(100 * rc / actions, 3) if actions else 0.0,
        "recall_detectable": round(rc / detectable, 3) if detectable else None,
        "detectable_denominator": int(detectable),
        "false_positive_rate": round(_sum(eps, "unverified_reports") / reports, 3) if reports else 0.0,
        "unmapped_verified_findings": int(_sum(eps, "unmapped_verified")),
        "episodes_with_native_bug": sum(1 for e in eps if e.get("native_found")),
        "mean_actions_to_first_defect": round(statistics.mean(firsts), 2) if firsts else None,
        "median_actions_to_first_defect": statistics.median(firsts) if firsts else None,
        "actions_per_defect": round(actions / rc, 2) if rc else None,
        "mean_workflows_covered": round(statistics.mean(e["workflows_covered"] for e in eps), 2),
        "mean_valid_action_fraction": round(_sum(eps, "valid_actions") / actions, 3),
        "mean_episode_wall_clock_s": round(statistics.mean(e["wall_clock_s"] for e in eps), 3),
        "distinct_templates_found": found_templates,
        "per_bug_recall": {b: {"found": v[0], "of": v[1], "rate": round(v[0] / v[1], 3)} for b, v in sorted(per_bug.items())},
        "harness_errors": 0,
    }


def stratum_recall(eps: list[dict[str, Any]], bugs: list[str]) -> dict[str, Any]:
    found = of = 0
    for e in eps:
        for b in e["detectable_bugs"]:
            if b in bugs:
                of += 1
                found += int(b in e["root_causes"])
    return {"found": found, "of": of, "rate": round(found / of, 3) if of else None}


def paired_bootstrap(eps_a: list[dict[str, Any]], eps_b: list[dict[str, Any]], resamples: int = 2000,
                     seed: int = 0) -> dict[str, Any]:
    """Difference A - B in defects/100 actions, resampling *scenarios* (pairs) with replacement.
    Scenarios with a harness error in either arm are dropped from both arms."""
    a = {e["scenario_public_id"]: e for e in eps_a if not e.get("harness_error")}
    b = {e["scenario_public_id"]: e for e in eps_b if not e.get("harness_error")}
    keys = sorted(set(a) & set(b))
    if not keys:
        return {"n_pairs": 0}

    def rate(sel: list[str], d: dict[str, dict[str, Any]]) -> float:
        acts = sum(d[k]["actions"] for k in sel)
        return 100 * sum(len(d[k]["root_causes"]) for k in sel) / acts if acts else 0.0

    point = rate(keys, a) - rate(keys, b)
    r = random.Random(seed)
    diffs = []
    for _ in range(resamples):
        s = [keys[r.randrange(len(keys))] for _ in keys]
        diffs.append(rate(s, a) - rate(s, b))
    diffs.sort()
    lo, hi = diffs[int(0.025 * resamples)], diffs[int(0.975 * resamples) - 1]
    wins = sum(len(a[k]["root_causes"]) > len(b[k]["root_causes"]) for k in keys)
    losses = sum(len(a[k]["root_causes"]) < len(b[k]["root_causes"]) for k in keys)
    verdict = "A better" if lo > 0 else ("B better" if hi < 0 else "inconclusive")
    return {"n_pairs": len(keys), "diff_defects_per_100": round(point, 3), "ci95": [round(lo, 3), round(hi, 3)],
            "wins": wins, "losses": losses, "ties": len(keys) - wins - losses, "verdict": verdict,
            "label": "exploratory" if len(keys) < 30 else "pre-registered"}


def summarize(episodes: list[dict[str, Any]], strata: dict[str, list[str]] | None = None,
              reference: str = "dqn", resamples: int = 2000,
              pairs: list[list[str]] | None = None) -> dict[str, Any]:
    """Paired comparisons: ``reference`` vs every other policy, plus any explicit ``pairs`` [A, B]
    (pre-registered hypotheses, e.g. hybrid vs heuristic)."""
    by_policy: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in episodes:
        by_policy[e["policy_name"]].append(e)
    out: dict[str, Any] = {"policies": {}, "comparisons": {}}
    for name, eps in sorted(by_policy.items()):
        m = policy_metrics(eps)
        m["harness_errors"] = sum(1 for e in eps if e.get("harness_error"))
        if strata:
            m["strata"] = {k: stratum_recall([e for e in eps if not e.get("harness_error")], v) for k, v in strata.items()}
        out["policies"][name] = m
    if reference in by_policy:
        for name in by_policy:
            if name != reference:
                out["comparisons"][f"{reference}_vs_{name}"] = paired_bootstrap(by_policy[reference], by_policy[name],
                                                                                resamples)
    for a, b in pairs or []:
        key = f"{a}_vs_{b}"
        if a in by_policy and b in by_policy and key not in out["comparisons"]:
            out["comparisons"][key] = paired_bootstrap(by_policy[a], by_policy[b], resamples)
    return out
