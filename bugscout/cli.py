"""BugScout command line: ``python -m bugscout.cli <command>`` (or the ``bugscout`` script)."""

from __future__ import annotations

import argparse
import functools
import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STRATA = {"shared_family_unseen_template": ["B17", "B18", "B20"],
          "new_family": ["B14", "B15", "B16", "B19"]}
# sealed2: by interaction depth of the documented witness (single action vs 2+ actions in combination)
STRATA_SEALED2 = {"single_step": ["B23", "B26"],
                  "multi_step": ["B21", "B22", "B24", "B25", "B27", "B28"]}
# sealed3: same stratification rule as sealed2 (interaction depth of the documented witness)
STRATA_SEALED3 = {"single_step": ["B32", "B34"],
                  "multi_step": ["B29", "B30", "B31", "B33", "B35", "B36"]}
# sealed4: same stratification rule as sealed2/sealed3 (interaction depth of the documented witness)
STRATA_SEALED4 = {"single_step": ["B40", "B44"],
                  "multi_step": ["B37", "B38", "B39", "B41", "B42", "B43"]}
# sealed5: same stratification rule as sealed2-sealed4 (interaction depth of the documented witness)
STRATA_SEALED5 = {"single_step": ["B46", "B47", "B49", "B52"],
                  "multi_step": ["B45", "B48", "B50", "B51"]}
STRATA_BY_SPLIT = {"sealed": STRATA, "sealed2": STRATA_SEALED2, "sealed3": STRATA_SEALED3, "sealed4": STRATA_SEALED4,
                   "sealed5": STRATA_SEALED5}
BROWSER_ONLY_BY_SPLIT = {"sealed": ["B14", "B16"], "sealed2": ["B28"], "sealed3": ["B36"], "sealed4": [],
                         "sealed5": []}
SPLIT_CHOICES = ["train", "validation", "sealed", "sealed2", "sealed3", "sealed4", "sealed5"]


def strata_for(split: str) -> dict[str, list[str]] | None:
    return STRATA_BY_SPLIT.get(split)


def _resolve_seed(seed: int | None) -> int:
    if seed is None:
        seed = secrets.randbelow(2**31 - 1) + 1
        print(f"*** no --seed given; drew seed={seed} from system entropy (recorded in the run manifest) ***")
    return seed


# ----------------------------------------------------------------------------- app
def cmd_app_serve(a: argparse.Namespace) -> None:
    from app.backend.main import main as serve

    serve(["--port", str(a.port), "--control-port", str(a.control_port)])


# ----------------------------------------------------------------------------- suites
SUITES: dict[str, dict[str, Any]] = {
    "validation": {"pool": ["B11", "B12", "B13"], "k": (1, 3), "clean": 3, "file": "validation.yaml",
                   "note": "Validation catalog (B11-B13: data-fidelity, date, export). Used for checkpoint selection."},
    "sealed": {"pool": ["B14", "B15", "B16", "B17", "B18", "B19", "B20"], "k": (2, 4), "clean": 4,
               "file": "sealed_eval.yaml",
               "note": "SEALED final evaluation. B14-B16 + 4 templates added before final evaluation (B17-B20). "
                       "Never used for training or model selection."},
    "sealed2": {"pool": ["B21", "B22", "B23", "B24", "B25", "B26", "B27", "B28"], "k": (2, 4), "clean": 4,
                "file": "sealed_v2.yaml",
                "note": "SEALED v2 final evaluation (B21-B28), authored independently of policy design after the "
                        "first sealed split was used. Never used for training or model selection."},
    "sealed3": {"pool": ["B29", "B30", "B31", "B32", "B33", "B34", "B35", "B36"], "k": (2, 4), "clean": 4,
                "file": "sealed_v3.yaml",
                "note": "SEALED v3 final evaluation (B29-B36), authored independently of policy design after "
                        "sealed2 was used. Never used for training or model selection."},
    "sealed4": {"pool": ["B37", "B38", "B39", "B40", "B41", "B42", "B43", "B44"], "k": (2, 4), "clean": 4,
                "file": "sealed_v4.yaml",
                "note": "SEALED v4 final evaluation (B37-B44), authored independently of policy design after "
                        "sealed3 was used. Never used for training or model selection."},
    "sealed5": {"pool": ["B45", "B46", "B47", "B48", "B49", "B50", "B51", "B52"], "k": (1, 3), "clean": 4,
                "file": "sealed_v5.yaml",
                "note": "SEALED v5 final evaluation (B45-B52), authored independently of policy design after "
                        "sealed4 was used. Never used for training or model selection."},
}


def cmd_suite_generate(a: argparse.Namespace) -> None:
    import hashlib

    import yaml

    from bugscout.scenarios import SPLIT_DIR, generate_manifest

    if a.split == "train":
        print("train split is generative (configs/splits/train.yaml); nothing to generate")
        return
    s = SUITES[a.split]
    path = SPLIT_DIR / s["file"]
    if path.exists() and not a.force:
        sys.exit(f"{path} exists; refusing to overwrite a frozen manifest (use --force and mark the old one contaminated)")
    eps = generate_manifest(a.split, s["pool"], a.episodes, a.seed, s["k"], clean=s["clean"])
    doc: dict[str, Any] = {"split": a.split, "version": f"split-{a.split}-v1", "generator_seed": a.seed,
                           "bug_pool": s["pool"], "note": s["note"], "episodes": eps}
    if a.split in STRATA_BY_SPLIT:
        doc["strata"] = STRATA_BY_SPLIT[a.split]
        doc["browser_only"] = BROWSER_ONLY_BY_SPLIT[a.split]
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))
    print(f"wrote {path} ({len(eps)} episodes) sha256={hashlib.sha256(path.read_bytes()).hexdigest()}")


def cmd_suite_validate(a: argparse.Namespace) -> None:
    """Every template in the split is reachable: a scripted public action sequence exposes it."""
    from bugscout.reachability import check_split

    ok = check_split(a.split)
    sys.exit(0 if ok else 1)


# ----------------------------------------------------------------------------- train / eval
def cmd_train(a: argparse.Namespace) -> None:
    from bugscout.rl.train import train

    algo = a.algo or "dqn"
    tag = ("train" if algo == "dqn" else f"train-{algo}") + ("" if not a.no_shaping else "-noshaping")
    train(a.config, _resolve_seed(a.seed), a.steps, shaping=not a.no_shaping, tag=tag, algo=algo)


def _scenarios(split: str, episodes: int | None) -> list[Any]:
    from bugscout.scenarios import SEALED_SPLITS, FixedScenarioSource, TrainScenarioSource

    if split == "train":
        src = TrainScenarioSource(seed=424242)
        return [src.next() for _ in range(episodes or 30)]
    fixed = FixedScenarioSource(split, allow_sealed=(split in SEALED_SPLITS), limit=episodes)
    return list(fixed)


def cmd_evaluate(a: argparse.Namespace) -> None:
    import yaml

    from bugscout.rl.env import EnvConfig, make_fast_env
    from bugscout.rl.eval import evaluate
    from bugscout.rl.policies import make_policy
    from bugscout.scenarios import ExplicitScenarios, manifest_sha256
    from bugscout.telemetry.logging import RunWriter, environment_info, new_run_id, sha256_file, utc_now
    from bugscout.telemetry.report import build_report

    ecfg = yaml.safe_load((ROOT / "configs" / "eval.yaml").read_text())["evaluation"]
    policies = a.policy or ecfg["policies"]
    models = {"dqn": a.model, "ppo": getattr(a, "ppo_model", None), "rppo": getattr(a, "rppo_model", None),
              "ppo_cur": getattr(a, "ppo_cur_model", None), "ppo_cur_nobug": getattr(a, "ppo_cur_nobug_model", None)}
    for p_ in models:
        if p_ in policies and not models[p_]:
            sys.exit(f"a checkpoint is required when evaluating the {p_} policy (--model / --ppo-model / --rppo-model)")
    if a.provider == "namespace":
        from bugscout.orchestration.coordinator import run_devbox_evaluation

        run_devbox_evaluation(a)
        return
    run_id = a.run_id or new_run_id(f"eval-{a.split}-{a.executor}")
    run_dir = Path(a.run_root) / run_id
    w = RunWriter(run_dir)
    scenarios = _scenarios(a.split, a.episodes)
    model_sha = sha256_file(a.model) if a.model else None
    ckpt_shas = {p_: sha256_file(m) for p_, m in models.items() if m and p_ in policies}
    manifest = {"run_id": run_id, "kind": "evaluation", "started_at": utc_now(), "split": a.split,
                "split_manifest_sha256": manifest_sha256(a.split), "executor": a.executor, "provider": a.provider,
                "policies": policies, "episodes_per_policy": len(scenarios), "checkpoint": a.model,
                "checkpoint_sha256": model_sha, "checkpoints": {p_: models[p_] for p_ in ckpt_shas},
                "checkpoint_sha256s": ckpt_shas, "order_seed": ecfg["order_seed"], "baseline_seed": ecfg["baseline_seed"],
                "max_actions": 35, "bootstrap_resamples": ecfg["bootstrap_resamples"],
                "bug_catalog_sha256": sha256_file(ROOT / "configs" / "bug_catalog.yaml"),
                "strata": strata_for(a.split), **environment_info()}
    w.write_json("manifest.json", manifest)
    mk = {p: functools.partial(make_policy, p, seed=ecfg["baseline_seed"], model_path=models.get(p)) for p in policies}
    cfg = EnvConfig(run_id=run_id, artifact_dir=str(run_dir))
    server = None
    try:
        if a.executor == "fast":
            env = make_fast_env(ExplicitScenarios(), cfg)
        else:
            from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
            from bugscout.harness import EpisodeRunner
            from bugscout.rl.env import BugScoutEnv

            cfg.confirm = "deferred"
            server = AppServer().start()
            bx = BrowserActionExecutor(server, trace=True, headless=not a.headed)
            env = BugScoutEnv(EpisodeRunner(HttpController(server), bx, HttpProbe(server)),
                              ExplicitScenarios(), cfg)
            bx.start_episode()
            manifest["browser_version"] = bx.browser_version
            w.write_json("manifest.json", manifest)
        evaluate(env, mk, scenarios, w, order_seed=ecfg["order_seed"], checkpoint_sha256=ckpt_shas,
                 trace_dir=run_dir / "traces" if a.executor == "browser" else None, progress=print)
        env.close()
    finally:
        if server:
            server.stop()
    manifest["finished_at"] = utc_now()
    w.write_json("manifest.json", manifest)
    s = build_report(run_dir)
    print(json.dumps({n: {k: m.get(k) for k in ("episodes", "verified_unique_defects_per_100_actions",
                                                  "recall_detectable", "false_positive_rate")}
                      for n, m in s["policies"].items()}, indent=1))
    for k, c in s["comparisons"].items():
        print(k, c)
    print(f"run dir: {run_dir}")


def cmd_report(a: argparse.Namespace) -> None:
    from bugscout.telemetry.report import build_report

    s = build_report(a.run_dir)
    print((Path(a.run_dir) / "REPORT.md").read_text())
    _ = s


def cmd_parity(a: argparse.Namespace) -> None:
    from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe
    from bugscout.executors.fast import FastActionExecutor, InProcessApp
    from bugscout.executors.parity import parity_scenarios, random_sequences, run_parity
    from bugscout.harness import EpisodeRunner
    from bugscout.scenarios import InProcessController

    bug_sets = [(), ("B07",), ("B01", "B15"), ("B09",), ("B06", "B03"), ("B14", "B16"), ("B10", "B11", "B12"),
                ("B13", "B19", "B20"), ("B17", "B18"), ("B04", "B05", "B08"), ("B02",)]
    app = InProcessApp()
    fast = EpisodeRunner(InProcessController(app), FastActionExecutor(app), app)
    with AppServer() as srv:
        bx = BrowserActionExecutor(srv)
        br = EpisodeRunner(HttpController(srv), bx, HttpProbe(srv))
        rep = run_parity(fast, br, parity_scenarios(a.sequences, a.seed, bug_sets),
                         random_sequences(a.sequences, a.length, a.seed + 1))
        bx.close()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep.to_json(), indent=2, ensure_ascii=False))
    print(json.dumps({k: v for k, v in rep.to_json().items() if k != "examples"}, indent=1))
    print("parity", "OK" if rep.ok(a.tolerance) else "FAILED", f"(tolerance {a.tolerance}) -> {out}")
    sys.exit(0 if rep.ok(a.tolerance) else 1)


def cmd_demo(a: argparse.Namespace) -> None:
    if a.provider == "namespace":
        from bugscout.orchestration.coordinator import run_devbox_demo

        run_devbox_demo(a)
        return
    from bugscout.demo import run_session

    res = run_session(a.policy, a.model if a.policy == "dqn" else None, a.split, a.scenario_index, a.live_dir,
                      a.step_delay, a.headed, "local", None)
    print(res["steps"])
    print(json.dumps([(f["fingerprint"], f["oracle_status"]) for f in res["findings"]]))


def cmd_dashboard(a: argparse.Namespace) -> None:
    from bugscout.dashboard.server import serve

    serve(a.runs_root, a.port)


def cmd_devboxes(a: argparse.Namespace) -> None:
    from bugscout.orchestration.lifecycle import cleanup_owned, list_owned

    if a.devbox_cmd == "list-owned":
        for b in list_owned():
            print(json.dumps(b))
    else:
        cleanup_owned(older_than=a.older_than, dry_run=not a.yes)


def main(argv: list[str] | None = None) -> None:
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
    p = argparse.ArgumentParser(prog="bugscout")
    sub = p.add_subparsers(dest="cmd", required=True)

    app = sub.add_parser("app").add_subparsers(dest="app_cmd", required=True)
    sv = app.add_parser("serve")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--control-port", type=int, default=8001)
    sv.set_defaults(fn=cmd_app_serve)

    su = sub.add_parser("suite").add_subparsers(dest="suite_cmd", required=True)
    g = su.add_parser("generate")
    g.add_argument("--split", required=True, choices=SPLIT_CHOICES)
    g.add_argument("--seed", type=int, default=111)
    g.add_argument("--episodes", type=int, default=30)
    g.add_argument("--force", action="store_true")
    g.set_defaults(fn=cmd_suite_generate)
    v = su.add_parser("validate")
    v.add_argument("--split", required=True, choices=SPLIT_CHOICES)
    v.set_defaults(fn=cmd_suite_validate)

    t = sub.add_parser("train")
    t.add_argument("--config", default="configs/train.yaml")
    t.add_argument("--seed", type=int, default=None)
    t.add_argument("--steps", type=int, default=None)
    t.add_argument("--no-shaping", action="store_true", help="shaping ablation: bug reward + costs only")
    t.add_argument("--algo", choices=["dqn", "ppo", "rppo"], default=None,
                   help="dqn (default), ppo = MaskablePPO, rppo = RecurrentPPO (LSTM)")
    t.set_defaults(fn=cmd_train)

    e = sub.add_parser("evaluate")
    e.add_argument("--policy", action="append", choices=["random", "heuristic", "coverage", "explore", "hybrid", "dqn", "ppo", "rppo",
                                                         "ppo_cur", "ppo_cur_nobug"])
    e.add_argument("--model")
    e.add_argument("--ppo-model", help="MaskablePPO checkpoint for --policy ppo")
    e.add_argument("--rppo-model", help="RecurrentPPO checkpoint for --policy rppo")
    e.add_argument("--ppo-cur-model", help="curiosity-trained MaskablePPO checkpoint for --policy ppo_cur")
    e.add_argument("--ppo-cur-nobug-model", help="pure-curiosity MaskablePPO checkpoint for --policy ppo_cur_nobug")
    e.add_argument("--split", default="validation", choices=SPLIT_CHOICES)
    e.add_argument("--episodes", type=int, default=None)
    e.add_argument("--executor", default="fast", choices=["fast", "browser"])
    e.add_argument("--provider", default="local", choices=["local", "namespace"])
    e.add_argument("--workers", type=int, default=2)
    e.add_argument("--live", action="store_true", help="really create Namespace Devboxes (needs ALLOW_NAMESPACE_BILLING=1)")
    e.add_argument("--headed", action="store_true")
    e.add_argument("--run-root", default="artifacts/runs")
    e.add_argument("--run-id", default=None)
    e.set_defaults(fn=cmd_evaluate)

    r = sub.add_parser("report")
    r.add_argument("--run-dir", required=True)
    r.set_defaults(fn=cmd_report)

    pa = sub.add_parser("parity")
    pa.add_argument("--sequences", type=int, default=100)
    pa.add_argument("--length", type=int, default=25)
    pa.add_argument("--seed", type=int, default=7)
    pa.add_argument("--tolerance", type=float, default=0.0)
    pa.add_argument("--out", default="artifacts/reports/parity.json")
    pa.set_defaults(fn=cmd_parity)

    dm = sub.add_parser("demo", help="one live real-browser episode streamed to the dashboard")
    dm.add_argument("--policy", default="dqn", choices=["random", "heuristic", "coverage", "explore", "hybrid", "dqn"])
    dm.add_argument("--model", default="artifacts/models/best.zip")
    dm.add_argument("--split", default="validation", choices=["validation", "sealed", "sealed2", "sealed3", "sealed4",
                                                                   "sealed5"])
    dm.add_argument("--scenario-index", type=int, default=0)
    dm.add_argument("--step-delay", type=float, default=0.6)
    dm.add_argument("--live-dir", default="artifacts/live")
    dm.add_argument("--run-root", default="artifacts/runs")
    dm.add_argument("--headed", action="store_true")
    dm.add_argument("--provider", default="local", choices=["local", "namespace"])
    dm.add_argument("--live", action="store_true")
    dm.set_defaults(fn=cmd_demo)

    d = sub.add_parser("dashboard")
    d.add_argument("--runs-root", default="artifacts/runs")
    d.add_argument("--run-dir", default=None, help="accepted for spec compatibility; dashboard lists all runs")
    d.add_argument("--port", type=int, default=8050)
    d.set_defaults(fn=cmd_dashboard)

    dv = sub.add_parser("devboxes").add_subparsers(dest="devbox_cmd", required=True)
    dv.add_parser("list-owned").set_defaults(fn=cmd_devboxes)
    c = dv.add_parser("cleanup-owned")
    c.add_argument("--older-than", default="2h")
    c.add_argument("--yes", action="store_true", help="actually expire (default is a dry run)")
    c.set_defaults(fn=cmd_devboxes)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
