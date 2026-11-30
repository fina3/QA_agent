"""Computer-use-style LLM tester pilot: the LLM, hybrid and heuristic policies on the same scenarios,
in real Chromium, scored by the same oracle.

Scenarios: the first N entries of the sealed2 manifest, in manifest order (declared before running).
The wall-clock cap is raised to 1 h per episode for every policy, so that model latency isn't
truncated. Everything else matches the browser evaluation.

usage: python scripts/llm_pilot.py --episodes 8 [--model sonnet] [--policies llm,hybrid,heuristic]
"""

from __future__ import annotations

import argparse
import functools
import json
from pathlib import Path

import yaml

from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
from bugscout.harness import EpisodeRunner
from bugscout.llm_agent import LLMTesterPolicy
from bugscout.rl.env import BugScoutEnv, EnvConfig
from bugscout.rl.eval import evaluate
from bugscout.rl.policies import make_policy
from bugscout.scenarios import ExplicitScenarios, FixedScenarioSource, manifest_sha256
from bugscout.telemetry.logging import RunWriter, environment_info, new_run_id, sha256_file, utc_now
from bugscout.telemetry.report import build_report

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=8)
    ap.add_argument("--split", default="sealed2")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--policies", default="llm,hybrid,heuristic")
    ap.add_argument("--run-id")
    ap.add_argument("--prompt-version", default="v1", choices=["v1", "v2", "v3"])
    a = ap.parse_args()
    ecfg = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())["evaluation"]
    policies = a.policies.split(",")
    run_id = a.run_id or new_run_id(f"llm-pilot-{a.split}")
    run_dir = ROOT / "artifacts" / "runs" / run_id
    w = RunWriter(run_dir)
    scenarios = list(FixedScenarioSource(a.split, allow_sealed=True, limit=a.episodes))
    pairs = [[p, q] for i, p in enumerate(policies) for q in policies[i + 1:]]
    manifest = {"run_id": run_id, "kind": "llm-pilot", "started_at": utc_now(), "split": a.split,
                "split_manifest_sha256": manifest_sha256(a.split), "executor": "browser", "provider": "local",
                "policies": policies, "episodes_per_policy": len(scenarios),
                "scenario_ids": [s.public.scenario_public_id for s in scenarios], "llm_model": a.model,
                "llm_prompt_version": a.prompt_version,
                "llm_interface": "claude CLI -p (subscription, no API key); input = screenshot + own notes",
                "order_seed": ecfg["order_seed"], "baseline_seed": ecfg["baseline_seed"], "max_actions": 35,
                "wall_clock_cap_s": 3600, "bootstrap_resamples": ecfg["bootstrap_resamples"],
                "comparison_pairs": pairs, "bug_catalog_sha256": sha256_file(ROOT / "configs" / "bug_catalog.yaml"),
                **environment_info()}
    w.write_json("manifest.json", manifest)
    server = AppServer().start()
    try:
        bx = BrowserActionExecutor(server, trace=True)
        cfg = EnvConfig(run_id=run_id, artifact_dir=str(run_dir), confirm="deferred", wall_clock_cap_s=3600.0)
        env = BugScoutEnv(EpisodeRunner(HttpController(server), bx, HttpProbe(server)), ExplicitScenarios(), cfg)
        bx.start_episode()
        manifest["browser_version"] = bx.browser_version
        mk = {p: (functools.partial(LLMTesterPolicy, bx, run_dir / "llm", model=a.model, seed=ecfg["baseline_seed"],
                                    prompt_version=a.prompt_version)
                  if p == "llm" else functools.partial(make_policy, p, seed=ecfg["baseline_seed"]))
              for p in policies}
        evaluate(env, mk, scenarios, w, order_seed=ecfg["order_seed"], trace_dir=run_dir / "traces",
                 progress=lambda s: print(s, flush=True))
        env.close()
    finally:
        server.stop()
    manifest["finished_at"] = utc_now()
    w.write_json("manifest.json", manifest)
    s = build_report(run_dir)
    print(json.dumps({n: m["verified_unique_defects_per_100_actions"] for n, m in s["policies"].items()}))
    for k, c in s["comparisons"].items():
        print(k, c)
    print("run dir:", run_dir)


if __name__ == "__main__":
    main()
