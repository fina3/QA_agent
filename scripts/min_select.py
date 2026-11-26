"""Checkpoint selection by weakest-link (min) aggregation, after Fan et al., "Rewarding Reasoning, Not
Answers" (PROSE, arXiv 2609.16660): a mean of proxy scores can be raised by excelling at the easy parts,
the minimum only by fixing the weakest one.

Every saved checkpoint of the given training runs is re-scored on the validation split (fast adapter)
with two aggregations:
  mean = verified unique defects per 100 actions (the rule used so far),
  min  = min over validation templates (B11, B12, B13) of per-template recall
         (episodes where the template was injected AND found / episodes where it was injected).
Selection by min: highest min, ties -> higher mean -> earlier step. Writes configs/min_selection.yaml.

usage: python scripts/min_select.py --algo dqn RUN [RUN ...]   (repeat per algorithm with --append)
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

from bugscout.rl.env import EnvConfig, make_fast_env
from bugscout.rl.train import validate
from bugscout.scenarios import FixedScenarioSource
from bugscout.telemetry.logging import sha256_file

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "configs" / "min_selection.yaml"


def load(path: Path, algo: str):
    if algo == "dqn":
        from stable_baselines3 import DQN

        return DQN.load(path, device="cpu")
    from sb3_contrib import MaskablePPO

    return MaskablePPO.load(path, device="cpu")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--algo", required=True, choices=["dqn", "ppo"])
    ap.add_argument("--append", action="store_true")
    ap.add_argument("runs", nargs="+")
    a = ap.parse_args()
    scen = FixedScenarioSource("validation")
    env = make_fast_env(scen, EnvConfig(run_id="min-select"))
    rows = []
    for run in a.runs:
        for ck in sorted((ROOT / "artifacts/runs" / run / "models").glob("step_*.zip"),
                         key=lambda p: int(re.findall(r"\d+", p.stem)[0])):
            m, eps = validate(load(ck, a.algo), env, scen, a.algo, return_episodes=True)
            per = {}
            for b in ("B11", "B12", "B13"):
                inj = [e for e in eps if b in e["active_bugs"]]
                per[b] = round(sum(b in e["root_causes"] for e in inj) / len(inj), 3)
            rows.append({"run": run, "checkpoint": ck.name, "step": int(re.findall(r"\d+", ck.stem)[0]),
                         "mean": m["verified_unique_defects_per_100_actions"], "min": min(per.values()),
                         "per_template_recall": per})
            print(run[-20:], ck.name, rows[-1]["mean"], per, flush=True)
    by_min = max(rows, key=lambda r: (r["min"], r["mean"], -r["step"]))
    by_mean = max(rows, key=lambda r: (r["mean"], -r["step"]))
    doc = yaml.safe_load(OUT.read_text()) if a.append and OUT.exists() else {
        "source": "Fan et al., arXiv 2609.16660 (PROSE): min vs mean aggregation of a proxy score",
        "rule": "max over all checkpoints of min_b recall(B11..B13) on validation; ties -> mean -> earlier step"}
    for r in (by_min, by_mean):
        r["sha256"] = sha256_file(ROOT / "artifacts/runs" / r["run"] / "models" / r["checkpoint"])
    doc[a.algo] = {"selected_by_min": by_min, "selected_by_mean_same_pool": by_mean, "n_checkpoints": len(rows),
                   "all": rows}
    OUT.write_text(yaml.safe_dump(doc, sort_keys=False, width=140))
    print("by min:", by_min)
    print("by mean:", by_mean)


if __name__ == "__main__":
    main()
