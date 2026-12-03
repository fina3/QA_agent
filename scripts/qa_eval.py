"""Four-condition QA evaluation (configs/sealed4_plan.yaml), real Chromium, local.

Policies (paired: every policy runs every scenario, execution order shuffled per scenario):
  llm        LLM tester v3 drives and writes its own bug claims            -> condition B (+ replay)
  hybrid_obs hybrid drives; the LLM observer watches every action           -> conditions C, D (+ replay)
             the frozen rule-based observer (bugscout/oracle_frozen) watches the same actions -> A
  heuristic, random                                                          reference drivers
Hybrid is deterministic and the observers are passive, so A, C and D see the identical action
sequences. The frozen rule observer also watches every other policy (logged per policy).

usage: python -I scripts/qa_eval.py --split sealed3 --episodes 3 --run-id smoke-qa
"""

from __future__ import annotations

import argparse
import functools
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe  # noqa: E402
from bugscout.harness import EpisodeRunner  # noqa: E402
from bugscout.llm_agent import LLMTesterPolicy  # noqa: E402
from bugscout.observer import LLMObserver, Registry, Tracked  # noqa: E402
from bugscout.oracle_frozen.contracts import contract_for as frozen_contract  # noqa: E402
from bugscout.oracle_frozen.findings import Oracle as FrozenOracle  # noqa: E402
from bugscout.rl.env import BugScoutEnv, EnvConfig  # noqa: E402
from bugscout.rl.eval import evaluate  # noqa: E402
from bugscout.rl.policies import make_policy  # noqa: E402
from bugscout.scenarios import ExplicitScenarios, FixedScenarioSource, manifest_sha256  # noqa: E402
from bugscout.telemetry.logging import RunWriter, environment_info, new_run_id, sha256_file, utc_now  # noqa: E402
from bugscout.telemetry.report import build_report  # noqa: E402


class TrackedWithHooks(Tracked):
    def __init__(self, policy: Any, name: str, registry: Registry, hooks: list[Any]) -> None:
        super().__init__(policy, name, registry)
        self.hooks = hooks

    def reset(self, episode_seed: int) -> None:
        self.registry.seed = episode_seed
        super().reset(episode_seed)
        for h in self.hooks:
            h(episode_seed)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--policies", default="llm,hybrid_obs,heuristic,random")
    ap.add_argument("--run-id")
    a = ap.parse_args()
    ecfg = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())["evaluation"]
    policies = a.policies.split(",")
    run_id = a.run_id or new_run_id(f"qa4-{a.split}")
    run_dir = ROOT / "artifacts" / "runs" / run_id
    w = RunWriter(run_dir)
    scenarios = list(FixedScenarioSource(a.split, allow_sealed=True, limit=a.episodes))
    pairs = [["hybrid_obs", "llm"], ["hybrid_obs", "heuristic"], ["hybrid_obs", "random"], ["llm", "heuristic"],
             ["llm", "random"]]
    pairs = [p for p in pairs if set(p) <= set(policies)]
    manifest = {"run_id": run_id, "kind": "qa-four-conditions", "started_at": utc_now(), "split": a.split,
                "split_manifest_sha256": manifest_sha256(a.split), "executor": "browser", "provider": "local",
                "policies": policies, "episodes_per_policy": len(scenarios),
                "scenario_ids": [s.public.scenario_public_id for s in scenarios], "llm_model": a.model,
                "llm_prompt_version": "v3", "observer": "bugscout/observer.py (LLM), bugscout/oracle_frozen (rules)",
                "order_seed": ecfg["order_seed"], "baseline_seed": ecfg["baseline_seed"], "max_actions": 35,
                "wall_clock_cap_s": 3600, "bootstrap_resamples": ecfg["bootstrap_resamples"],
                "comparison_pairs": pairs, "bug_catalog_sha256": sha256_file(ROOT / "configs" / "bug_catalog.yaml"),
                **environment_info()}
    w.write_json("manifest.json", manifest)
    registry = Registry()
    rule_dir = run_dir / "rule_observer"
    rule_dir.mkdir(parents=True, exist_ok=True)

    def on_extra(name: str, step_index: int, action: str, params: dict[str, Any], vs: list[Any]) -> None:
        with (rule_dir / f"{registry.current}.jsonl").open("a") as f:
            for v in vs:
                c = frozen_contract(v.fingerprint)
                text = f"{v.summary} (expected: {c.expected}{'; ' + v.expected if v.expected else ''}; actual: {v.actual})"
                f.write(json.dumps({"episode_seed": registry.seed, "step": step_index + 1,
                                    "claim_after": step_index + 1, "action": action, "fingerprint": v.fingerprint,
                                    "reply": {"suspected_bug": text}}, ensure_ascii=False) + "\n")

    server = AppServer().start()
    try:
        bx = BrowserActionExecutor(server, trace=True)
        cfg = EnvConfig(run_id=run_id, artifact_dir=str(run_dir), confirm="deferred", wall_clock_cap_s=3600.0)
        runner = EpisodeRunner(HttpController(server), bx, HttpProbe(server))
        runner.extra_oracles = {"rules": FrozenOracle()}
        runner.on_extra = on_extra
        env = BugScoutEnv(runner, ExplicitScenarios(), cfg)
        bx.start_episode()
        manifest["browser_version"] = bx.browser_version
        observer = LLMObserver(bx, run_dir / "observer", registry, "hybrid_obs", model=a.model, runner=runner) \
            if "hybrid_obs" in policies else None

        def build(name: str) -> Any:
            if name == "llm":
                pol = LLMTesterPolicy(bx, run_dir / "llm", model=a.model, seed=ecfg["baseline_seed"], prompt_version="v3")
                return TrackedWithHooks(pol, name, registry, [])
            if name == "hybrid_obs":
                assert observer is not None
                return TrackedWithHooks(make_policy("hybrid", seed=ecfg["baseline_seed"]), name, registry, [observer.reset])
            return TrackedWithHooks(make_policy(name, seed=ecfg["baseline_seed"]), name, registry, [])

        evaluate(env, {p: functools.partial(build, p) for p in policies}, scenarios, w, order_seed=ecfg["order_seed"],
                 trace_dir=run_dir / "traces", progress=lambda s: print(s, flush=True))
        env.close()
    finally:
        server.stop()
    manifest["finished_at"] = utc_now()
    w.write_json("manifest.json", manifest)
    s = build_report(run_dir)
    print(json.dumps({n: m["verified_unique_defects_per_100_actions"] for n, m in s["policies"].items()}))
    print("run dir:", run_dir)


if __name__ == "__main__":
    main()
