"""QA-team study driver (configs/team_plan.yaml): every scenario is run under every condition
(solo / swarm / planned), condition order shuffled per scenario with a fixed seed.

usage: python -I scripts/team_eval.py --split sealed4 --episodes 2 --run-id team-smoke [--budget 60]
       -> artifacts/runs/<run-id>/{manifest.json, episodes.jsonl, <condition>/<scenario>/...}
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bugscout.scenarios import FixedScenarioSource, manifest_sha256  # noqa: E402
from bugscout.team.runner import CONDITIONS, run_condition  # noqa: E402
from bugscout.telemetry.logging import environment_info, sha256_file, utc_now  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--episodes", type=int, default=20)
    ap.add_argument("--budget", type=int, default=60, help="total browser actions per scenario per condition")
    ap.add_argument("--team", type=int, default=4)
    ap.add_argument("--map-budget", type=int, default=8)
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--order-seed", type=int, default=2028)
    ap.add_argument("--run-id", required=True)
    a = ap.parse_args()
    run_dir = ROOT / "artifacts" / "runs" / a.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    scenarios = list(FixedScenarioSource(a.split, allow_sealed=True, limit=a.episodes))
    conds = a.conditions.split(",")
    man = {"run_id": a.run_id, "kind": "qa-team", "started_at": utc_now(), "split": a.split,
           "split_manifest_sha256": manifest_sha256(a.split), "budget": a.budget, "team": a.team,
           "map_budget": a.map_budget, "conditions": conds, "model": a.model, "order_seed": a.order_seed,
           "scenario_ids": [s.public.scenario_public_id for s in scenarios],
           "bug_catalog_sha256": sha256_file(ROOT / "configs" / "bug_catalog.yaml"), **environment_info()}
    (run_dir / "manifest.json").write_text(json.dumps(man, indent=1))
    done = set()
    ep_path = run_dir / "episodes.jsonl"
    if ep_path.exists():  # resume: skip finished (scenario, condition) pairs
        done = {(r["scenario"], r["condition"]) for r in map(json.loads, ep_path.read_text().splitlines())}
    rng = random.Random(a.order_seed)
    for sc in scenarios:
        order = conds[:]
        rng.shuffle(order)
        sid = sc.public.scenario_public_id
        for c in order:
            if (sid, c) in done:
                continue
            out = run_dir / c / sid
            if out.exists():  # a half-finished attempt: keep it aside, never mix logs
                out.rename(out.with_name(sid + f".aborted-{utc_now().replace(':', '')}"))
            s = run_condition(sc, c, out, budget=a.budget, team=a.team, map_budget=a.map_budget, model=a.model)
            with ep_path.open("a") as f:
                f.write(json.dumps(s) + "\n")
            print(sid, c, s["wall_clock_s"], "s", [w["error"] for w in s["workers"] if w["error"]], flush=True)
    man["finished_at"] = utc_now()
    (run_dir / "manifest.json").write_text(json.dumps(man, indent=1))
    print("run dir:", run_dir)


if __name__ == "__main__":
    main()
