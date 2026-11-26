"""DRIFT-Sampler evaluation: trained checkpoints acted on by softmax(score / temperature) instead of
greedily, next to baselines, on one split in the fast adapter.

usage: python scripts/sampler_eval.py --split validation --model dqn=artifacts/models/dqn_s222.zip:dqn \
           --model ppo=artifacts/models/ppo_s111.zip:ppo --temps 0.1,0.25,0.5,1,2 [--baselines random,heuristic]
  each --model is NAME=PATH:ALGO; one policy per (model, temperature) is evaluated, named NAME@T.
  --pick NAME@T,... evaluates only those (for the held-out run after selection on validation).
"""

from __future__ import annotations

import argparse
import functools
import json
from pathlib import Path

import yaml

from bugscout.rl.env import EnvConfig, make_fast_env
from bugscout.rl.eval import evaluate
from bugscout.rl.policies import TemperatureSampler, make_policy
from bugscout.scenarios import ExplicitScenarios, FixedScenarioSource, manifest_sha256
from bugscout.telemetry.logging import RunWriter, environment_info, sha256_file, utc_now
from bugscout.telemetry.report import build_report

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--model", action="append", default=[], help="NAME=PATH:ALGO")
    ap.add_argument("--temps", default="0.1,0.25,0.5,1,2")
    ap.add_argument("--pick", default="", help="comma list of NAME@T to evaluate instead of the full grid")
    ap.add_argument("--greedy", default="", help="comma list of make_policy names evaluated as-is (e.g. dqn,ppo)")
    ap.add_argument("--baselines", default="random,heuristic")
    ap.add_argument("--pairs", default="", help="semicolon list of A,B comparison pairs")
    ap.add_argument("--run-id", required=True)
    a = ap.parse_args()
    ecfg = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())["evaluation"]
    models = {}
    for spec in a.model:
        name, rest = spec.split("=", 1)
        path, algo = rest.rsplit(":", 1)
        models[name] = (path, algo)
    temps = [float(t) for t in a.temps.split(",") if t]
    wanted = [x for x in a.pick.split(",") if x] or [f"{n}@{t:g}" for n in models for t in temps]
    mk = {}
    for b in [x for x in a.baselines.split(",") if x]:
        mk[b] = functools.partial(make_policy, b, seed=ecfg["baseline_seed"])
    for g in [x for x in a.greedy.split(",") if x]:  # greedy checkpoint, path from the --model of the same name
        mk[g] = functools.partial(make_policy, models[g][1], seed=ecfg["baseline_seed"], model_path=models[g][0])
    for w_ in wanted:
        n, t = w_.split("@")
        path, algo = models[n]
        mk[w_] = functools.partial(TemperatureSampler, path, algo, float(t), seed=ecfg["baseline_seed"], name=w_)
    run_dir = ROOT / "artifacts" / "runs" / a.run_id
    w = RunWriter(run_dir)
    allow = a.split not in ("train", "validation")
    scenarios = list(FixedScenarioSource(a.split, allow_sealed=allow))
    pairs = [p.split(",") for p in a.pairs.split(";") if p]
    manifest = {"run_id": a.run_id, "kind": "sampler-eval", "started_at": utc_now(), "split": a.split,
                "split_manifest_sha256": manifest_sha256(a.split), "executor": "fast", "provider": "local",
                "policies": list(mk), "episodes_per_policy": len(scenarios),
                "models": {n: {"path": p, "algo": al, "sha256": sha256_file(p)} for n, (p, al) in models.items()},
                "sampler": "DRIFT-Sampler: softmax(standardised score / T) over valid actions, seeded per episode",
                "order_seed": ecfg["order_seed"], "baseline_seed": ecfg["baseline_seed"], "max_actions": 35,
                "bootstrap_resamples": ecfg["bootstrap_resamples"], "comparison_pairs": pairs,
                "bug_catalog_sha256": sha256_file(ROOT / "configs" / "bug_catalog.yaml"), **environment_info()}
    w.write_json("manifest.json", manifest)
    env = make_fast_env(ExplicitScenarios(), EnvConfig(run_id=a.run_id, artifact_dir=str(run_dir)))
    evaluate(env, mk, scenarios, w, order_seed=ecfg["order_seed"], progress=lambda s: None)
    env.close()
    manifest["finished_at"] = utc_now()
    w.write_json("manifest.json", manifest)
    s = build_report(run_dir)
    print(json.dumps({n: m["verified_unique_defects_per_100_actions"] for n, m in s["policies"].items()}))
    for k, c in s.get("comparisons", {}).items():
        print(k, {x: c[x] for x in c if x in ("diff", "ci95", "verdict", "wins_losses_ties")})


if __name__ == "__main__":
    main()
