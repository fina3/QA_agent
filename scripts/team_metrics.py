"""Metrics and hypothesis tests for the QA-team study (configs/team_plan.yaml).

Inputs in RUN_DIR (scripts/run_team.sh produces them): episodes.jsonl, <cond>/<scenario>/w*.jsonl,
planner.jsonl, team_verification_<cond>.json, claim_judgement_<cond>.json (diff-verified claims) and
claim_judgement_<cond>_raw.json (all claims).

A "verified bug" is an injected bug of that scenario named by at least one diff-verified claim the judge
labels SUPPORTED. Per condition and scenario:
  unique verified bugs, recall, precision (supported / distinct judged claims), duplicate reports
  (verified bugs reported by >= 2 workers), coverage (distinct controls touched by the team), control
  overlap (share of distinct controls touched by >= 2 workers), wall-clock time, time to the first
  verified bug, LLM calls / tokens / API-equivalent USD (workers + planner + verifier).
Writes RUN_DIR/team_metrics.json and RUN_DIR/TEAM_RESULTS.md.
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

CONDS = ("solo", "swarm", "planned")


def jl(p: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def boot(ids: list[str], stat: Any, n: int = 2000, seed: int = 2026) -> list[float | None]:
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        x = stat([rng.choice(ids) for _ in ids])
        if x == x:
            vals.append(x)
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 3), round(vals[int(0.975 * len(vals)) - 1], 3)] if vals else [None, None]


def judged(run: Path, name: str) -> dict[str, dict[str, Any]]:
    p = run / f"claim_judgement_{name}.json"
    if not p.exists():
        return {}
    out = {}
    for sid, v in json.loads(p.read_text())["episodes"].items():
        inj = set(v["injected"])
        steps = v.get("claim_steps", [])
        cl = v["judgement"].get("claims", [])
        good = [c for c in cl if c.get("label") == "SUPPORTED" and c.get("bug") in inj]
        workers_per_bug: dict[str, set[int]] = defaultdict(set)
        src_steps = []
        for c in good:
            for line in c.get("src") or []:
                if isinstance(line, int) and 1 <= line <= len(steps):
                    workers_per_bug[c["bug"]].add(steps[line - 1] // 1000)
                    src_steps.append(steps[line - 1])
        out[sid] = {"claims": len(cl), "supported": sum(c.get("label") == "SUPPORTED" for c in cl),
                    "named": {c["bug"] for c in good}, "injected": inj, "workers_per_bug": workers_per_bug,
                    "src_steps": src_steps}
    return out


def main() -> None:
    run = Path(sys.argv[1])
    man = json.loads((run / "manifest.json").read_text())
    eps = {(e["scenario"], e["condition"]): e for e in jl(run / "episodes.jsonl")}
    conds = [c for c in CONDS if c in man["conditions"]]
    ids = sorted({s for s, c in eps if all((s, k) in eps for k in conds)})
    rows: dict[str, Any] = {}
    per: dict[str, dict[str, dict[str, Any]]] = {}
    for c in conds:
        J = judged(run, c)
        Jraw = judged(run, c + "_raw")
        claims_log = {(r["episode_seed"], r["step"]): r for r in jl(run / f"team_claims_{c}.jsonl")}
        ver = json.loads((run / f"team_verification_{c}.json").read_text())["totals"] \
            if (run / f"team_verification_{c}.json").exists() else {}
        per[c] = {}
        tot_cost = tot_calls = tot_tokens = 0.0
        for sid in ids:
            sdir = run / c / sid
            ep = eps[(sid, c)]
            seed = ep["episode_seed"]
            logs = {p.stem: jl(p) for p in sdir.glob("w*.jsonl")}
            planner = jl(sdir / "planner.jsonl")
            calls = [r for lg in logs.values() for r in lg] + planner
            cost = sum(((r.get("llm") or {}).get("cost_usd") or 0) for r in calls)
            toks = sum(((r.get("llm") or {}).get("input_tokens") or 0) + ((r.get("llm") or {}).get("output_tokens") or 0)
                       + ((r.get("llm") or {}).get("cache_read_tokens") or 0)
                       + ((r.get("llm") or {}).get("cache_write_tokens") or 0) for r in calls)
            touched = {w: {r["act"].get("control") for r in lg if r.get("act", {}).get("control")} for w, lg in logs.items()}
            allc: dict[str, int] = defaultdict(int)
            for s in touched.values():
                for x in s:
                    allc[x] += 1
            j = J.get(sid) or {"claims": 0, "supported": 0, "named": set(), "injected": set(), "workers_per_bug": {},
                               "src_steps": []}
            ts = [claims_log[(seed, st)]["t_s"] for st in j["src_steps"] if (seed, st) in claims_log]
            per[c][sid] = {
                "verified_bugs": len(j["named"]), "injected": len(j["injected"]), "claims": j["claims"],
                "supported": j["supported"],
                "raw_bugs": len((Jraw.get(sid) or {}).get("named", set())),
                "duplicate_reports": sum(len(w) >= 2 for w in j["workers_per_bug"].values()),
                "coverage_controls": len(allc),
                "overlap_controls": round(sum(v >= 2 for v in allc.values()) / len(allc), 3) if allc and len(logs) > 1 else None,
                "wall_s": ep["wall_clock_s"], "first_verified_s": min(ts) if ts else None,
                "cost_usd": round(cost, 3), "llm_calls": len(calls), "tokens": int(toks),
                "worker_errors": sum(bool(w["error"]) for w in ep["workers"]),
                "action_failures": sum(1 for lg in logs.values() for r in lg if r.get("act_ok") is False),
                "named": sorted(j["named"]),
            }
            tot_cost += cost
            tot_calls += len(calls)
            tot_tokens += toks
        P = per[c]
        nb = sum(P[s]["verified_bugs"] for s in ids)
        ni = sum(P[s]["injected"] for s in ids)
        ncl = sum(P[s]["claims"] for s in ids)
        wall = sum(P[s]["wall_s"] for s in ids)
        vcost = ver.get("verifier_cost_usd", 0.0)
        firsts = [P[s]["first_verified_s"] for s in ids if P[s]["first_verified_s"] is not None]
        ov = [P[s]["overlap_controls"] for s in ids if P[s]["overlap_controls"] is not None]
        rows[c] = {
            "scenarios": len(ids), "verified_bugs": nb, "verified_bugs_per_scenario": round(nb / len(ids), 3),
            "recall": round(nb / ni, 3) if ni else None,
            "precision": round(sum(P[s]["supported"] for s in ids) / ncl, 3) if ncl else None, "distinct_claims": ncl,
            "raw_recall_unverified": round(sum(P[s]["raw_bugs"] for s in ids) / ni, 3) if ni else None,
            "duplicate_reports": sum(P[s]["duplicate_reports"] for s in ids),
            "coverage_controls_mean": round(sum(P[s]["coverage_controls"] for s in ids) / len(ids), 2),
            "overlap_controls_mean": round(sum(ov) / len(ov), 3) if ov else None,
            "wall_clock_s_mean": round(wall / len(ids), 1),
            "first_verified_s_median": sorted(firsts)[len(firsts) // 2] if firsts else None,
            "llm_calls": int(tot_calls), "tokens": int(tot_tokens), "worker_cost_usd": round(tot_cost, 2),
            "verifier_cost_usd": vcost, "replay_actions": ver.get("replay_actions"),
            "usd_per_verified_bug": round((tot_cost + vcost) / nb, 3) if nb else None,
            "verified_bugs_per_hour": round(nb / (wall / 3600), 2) if wall else None,
            "worker_errors": sum(P[s]["worker_errors"] for s in ids),
            "action_failure_share": round(sum(P[s]["action_failures"] for s in ids) / max(1, man["budget"] * len(ids)), 3),
        }

    def d(a: str, b: str, key: str):
        return lambda m: sum(per[a][s][key] for s in m) / len(m) - sum(per[b][s][key] for s in m) / len(m)

    H: dict[str, Any] = {}
    pairs = [("planned", "swarm"), ("planned", "solo"), ("swarm", "solo")]
    for i, (x, y) in enumerate(pairs, 1):
        if x in per and y in per:
            H[f"H{i}_verified_bugs_per_scenario_{x}_minus_{y}"] = {"point": round(d(x, y, "verified_bugs")(ids), 3),
                                                                   "ci95": boot(ids, d(x, y, "verified_bugs"))}
    if "planned" in per and "swarm" in per:
        def ov(m: list[str]) -> float:
            a = [per["planned"][s]["overlap_controls"] for s in m if per["planned"][s]["overlap_controls"] is not None]
            b = [per["swarm"][s]["overlap_controls"] for s in m if per["swarm"][s]["overlap_controls"] is not None]
            return (sum(a) / len(a) - sum(b) / len(b)) if a and b else float("nan")
        H["H4_control_overlap_planned_minus_swarm"] = {"point": round(ov(ids), 3), "ci95": boot(ids, ov)}
        H["coverage_planned_minus_swarm"] = {"point": round(d("planned", "swarm", "coverage_controls")(ids), 3),
                                             "ci95": boot(ids, d("planned", "swarm", "coverage_controls"))}
    out = {"run": run.name, "scenarios": len(ids), "conditions": rows, "hypotheses": H,
           "per_scenario": {c: per[c] for c in per}}
    (run / "team_metrics.json").write_text(json.dumps(out, indent=1, default=list))
    cols = list(next(iter(rows.values())).keys()) if rows else []
    md = [f"# QA team study - `{run.name}` ({len(ids)} scenarios, {man['budget']} actions per scenario per condition)", "",
          "| metric | " + " | ".join(rows) + " |", "|---|" + "---|" * len(rows)]
    md += [f"| {k} | " + " | ".join(str(rows[c][k]) for c in rows) + " |" for k in cols]
    md += ["", "## Hypotheses (paired bootstrap over scenarios, 2000 resamples, seed 2026)", "```json",
           json.dumps(H, indent=1), "```", "", "## Verified bugs per scenario", "",
           "| scenario | injected | " + " | ".join(per) + " |", "|---|---|" + "---|" * len(per)]
    for s in ids:
        md.append(f"| {s} | {per[conds[0]][s]['injected']} | " + " | ".join(",".join(per[c][s]["named"]) or "-" for c in per) + " |")
    (run / "TEAM_RESULTS.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:len(cols) + 12]))


if __name__ == "__main__":
    main()
