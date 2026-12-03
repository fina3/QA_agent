"""Metrics and hypothesis tests for the four-condition study (configs/sealed4_plan.yaml).

Reads a qa_eval run directory after replay verification and judging (scripts/run_qa4.sh) and writes
RUN_DIR/conditions.json and RUN_DIR/CONDITIONS.md.

  A  hybrid drives, frozen rule observer reports          (claim_judgement_A.json)
  B  LLM drives, LLM reports, diff-verified by replay     (claim_judgement_B.json; raw: _Braw)
  C  hybrid drives, LLM observer reports                  (claim_judgement_C.json)
  D  hybrid drives, LLM observer reports, diff-verified   (claim_judgement_D.json)

A "correct report" is a distinct claim the judge labels SUPPORTED for a bug injected in that scenario.
Driver actions are the 35 budgeted actions per episode; replay actions and LLM cost are reported separately.
Costs are the claude CLI's API-equivalent USD estimate (the subscription is not billed per call).
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

DRIVER = {"A": "hybrid_obs", "B": "llm", "C": "hybrid_obs", "D": "hybrid_obs"}
LOGS = {"A": "rule_observer/hybrid_obs.jsonl", "B": "llm/llm_steps.jsonl", "C": "observer/observer_steps.jsonl",
        "D": "observer/observer_steps.jsonl", "Braw": "llm/llm_steps.jsonl"}
VERIF = {"B": "replay_verification_llm.json", "D": "replay_verification_obs.json"}


def jl(p: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def per_scenario(j: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out = {}
    for sid, v in j["episodes"].items():
        cl = v["judgement"].get("claims", [])
        inj = set(v["injected"])
        good = [c for c in cl if c.get("label") == "SUPPORTED" and c.get("bug") in inj]
        named = {c["bug"] for c in good}
        first = None
        for c in good:
            for line in c.get("src") or []:
                if isinstance(line, int) and 1 <= line <= len(v.get("claim_after", [])):
                    k = v["claim_after"][line - 1]
                    first = k if first is None else min(first, k)
        out[sid] = {"claims": len(cl), "supported": sum(c.get("label") == "SUPPORTED" for c in cl), "named": named,
                    "injected": inj, "first_correct_after": first}
    return out


def boot(ids: list[str], stat, n: int = 2000, seed: int = 2026) -> list[float]:
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        smp = [rng.choice(ids) for _ in ids]
        x = stat(smp)
        if x == x:  # drop NaN resamples
            vals.append(x)
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 3), round(vals[int(0.975 * len(vals)) - 1], 3)] if vals else [None, None]


def main() -> None:
    run = Path(sys.argv[1])
    eps = jl(run / "episodes.jsonl")
    by_pol: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for e in eps:
        by_pol[e["policy_name"]][e["scenario_public_id"]] = e
    ids = sorted(by_pol["hybrid_obs"])
    J = {c: per_scenario(json.loads((run / f"claim_judgement_{c}.json").read_text()))
         for c in ("A", "B", "Braw", "C", "D") if (run / f"claim_judgement_{c}.json").exists()}
    for c in J:  # scenarios with no claims at all are absent from a judgement: add them as empty
        for sid in ids:
            inj = set(by_pol[DRIVER.get(c, "llm")][sid]["active_bugs"])
            J[c].setdefault(sid, {"claims": 0, "supported": 0, "named": set(), "injected": inj, "first_correct_after": None})
    cost: dict[str, dict[str, float]] = {}
    llm_log = jl(run / LOGS["B"])
    obs_log = jl(run / LOGS["C"])
    ver = {c: json.loads((run / f).read_text()) if (run / f).exists() else None for c, f in VERIF.items()}

    def llm_sum(rows: list[dict[str, Any]], key: str) -> float:
        return sum(((r.get("llm") or {}).get(key) or 0) for r in rows)

    for c in ("A", "B", "C", "D"):
        d_eps = by_pol[DRIVER[c]].values()
        wall = sum(e["wall_clock_s"] for e in d_eps)
        obs_lat = llm_sum(obs_log, "latency_s")
        if c == "A":
            usd, secs, calls = 0.0, wall - obs_lat, 0
        elif c == "B":
            usd, secs, calls = llm_sum(llm_log, "cost_usd"), wall, len(llm_log)
        else:
            usd, secs, calls = llm_sum(obs_log, "cost_usd"), wall, len(obs_log)
        rep_actions = 0
        if c in VERIF and ver[c]:
            t = ver[c]["totals"]
            usd += t["verifier_cost_usd"]
            secs += t["replay_seconds"] + t["verifier_llm_seconds"]
            calls += t["claims"]
            rep_actions = t["replay_actions"]
        cost[c] = {"llm_cost_usd": round(usd, 3), "seconds": round(secs, 1), "llm_calls": calls, "replay_actions": rep_actions}

    rows = {}
    for c in ("A", "B", "C", "D"):
        if c not in J:
            continue
        d = by_pol[DRIVER[c]]
        actions = sum(d[s]["actions"] for s in ids)
        named = sum(len(J[c][s]["named"]) for s in ids)
        inj = sum(len(J[c][s]["injected"]) for s in ids)
        claims = sum(J[c][s]["claims"] for s in ids)
        sup = sum(J[c][s]["supported"] for s in ids)
        firsts = [J[c][s]["first_correct_after"] for s in ids if J[c][s]["first_correct_after"] is not None]
        rows[c] = {
            "driver": DRIVER[c], "driver_actions": actions,
            "triggered_per_100": round(100 * sum(len(d[s]["root_causes"]) for s in ids) / actions, 3),
            "correct_reports_per_100": round(100 * named / actions, 3),
            "precision": round(sup / claims, 3) if claims else None, "distinct_claims": claims,
            "recall": round(named / inj, 3) if inj else None, "correct_reports": named,
            "mean_actions_to_first_correct_report": round(sum(firsts) / len(firsts), 2) if firsts else None,
            "scenarios_with_a_correct_report": len(firsts),
            **cost[c],
            "usd_per_correct_report": round(cost[c]["llm_cost_usd"] / named, 3) if named else None,
            "correct_reports_per_hour": round(named / (cost[c]["seconds"] / 3600), 2) if cost[c]["seconds"] else None,
            "episodes_with_native_bug_triggered": sum(bool(d[s].get("native_found")) for s in ids),
        }
    unplanted = {}
    for c in ("B", "D"):
        if ver.get(c):
            both = [x for x in ver[c]["claims"] if x["sut"] == "YES" and x["ref"] == "YES"]
            unplanted[c] = {"claims_reproducing_on_both_builds": len(both),
                            "examples": sorted({x["claim"][:160] for x in both})[:25]}

    # ---- hypotheses (paired bootstrap over scenarios)
    def rate(c: str, smp: list[str]) -> float:
        n = sum(len(J[c][s]["named"]) for s in smp)
        i = sum(len(J[c][s]["injected"]) for s in smp)
        return n / i if i else float("nan")

    def prec(c: str, smp: list[str]) -> float:
        n = sum(J[c][s]["claims"] for s in smp)
        return sum(J[c][s]["supported"] for s in smp) / n if n else float("nan")

    H: dict[str, Any] = {}
    if "A" in J and "C" in J:
        def union(smp: list[str]) -> float:
            n = sum(len(J["A"][s]["named"] | J["C"][s]["named"]) for s in smp)
            i = sum(len(J["A"][s]["injected"]) for s in smp)
            return n / i if i else float("nan")
        H["H2_recall_AuC_minus_A"] = {"point": round(union(ids) - rate("A", ids), 3),
                                      "ci95": boot(ids, lambda m: union(m) - rate("A", m)),
                                      "bug_instances_only_C": sum(len(J["C"][s]["named"] - J["A"][s]["named"]) for s in ids),
                                      "bug_instances_only_A": sum(len(J["A"][s]["named"] - J["C"][s]["named"]) for s in ids)}
    if "C" in J and "D" in J:
        H["H3_precision_D_minus_C"] = {"point": round(prec("D", ids) - prec("C", ids), 3),
                                       "ci95": boot(ids, lambda m: prec("D", m) - prec("C", m))}
        H["H3_recall_D_minus_C"] = {"point": round(rate("D", ids) - rate("C", ids), 3),
                                    "ci95": boot(ids, lambda m: rate("D", m) - rate("C", m))}
    if "B" in J and "D" in J:
        H["H4_correct_reports_per_scenario_D_minus_B"] = {
            "point": round(sum(len(J["D"][s]["named"]) - len(J["B"][s]["named"]) for s in ids) / len(ids), 3),
            "ci95": boot(ids, lambda m: sum(len(J["D"][s]["named"]) - len(J["B"][s]["named"]) for s in m) / len(m))}
    summ = json.loads((run / "summary.json").read_text())
    k = next((k for k in summ.get("comparisons", {}) if k in ("hybrid_obs_vs_llm", "llm_vs_hybrid_obs")), None)
    if k:
        H["H1_triggered_per_100_" + k] = summ["comparisons"][k]
    out = {"run": run.name, "scenarios": len(ids), "conditions": rows, "unplanted": unplanted, "hypotheses": H}
    (run / "conditions.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=list))
    cols = ["triggered_per_100", "correct_reports_per_100", "precision", "recall", "distinct_claims",
            "mean_actions_to_first_correct_report", "llm_calls", "llm_cost_usd", "usd_per_correct_report", "seconds",
            "correct_reports_per_hour", "replay_actions", "episodes_with_native_bug_triggered"]
    md = [f"# Four conditions - `{run.name}` ({len(ids)} scenarios)", "",
          "| metric | " + " | ".join(f"{c} ({DRIVER[c]})" for c in rows) + " |", "|---|" + "---|" * len(rows)]
    md += [f"| {m} | " + " | ".join(str(rows[c][m]) for c in rows) + " |" for m in cols]
    md += ["", "## Hypotheses", "```json", json.dumps(H, indent=1, default=list), "```", "", "## Unplanted candidates",
           "```json", json.dumps(unplanted, indent=1, ensure_ascii=False), "```"]
    (run / "CONDITIONS.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
