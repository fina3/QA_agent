"""CPU-only DQN training on the fast adapter, with periodic deterministic validation.

Checkpoint selection uses verified unique defects per 100 actions on the fixed *validation*
manifest (never the sealed split), subject to a false-positive ceiling. The final checkpoint is
always saved too.
"""

from __future__ import annotations

import os

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
os.environ.setdefault("OMP_NUM_THREADS", "2")

import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import psutil
import torch
import yaml
from stable_baselines3 import DQN
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.env_checker import check_env

from bugscout.rl.actions import ACTION_SCHEMA_VERSION
from bugscout.rl.env import ENV_SCHEMA_VERSION, BugScoutEnv, EnvConfig, make_fast_env
from bugscout.rl.observations import OBS_DIM, OBS_SCHEMA_VERSION
from bugscout.rl.rewards import RewardConfig
from bugscout.scenarios import FixedScenarioSource, TrainScenarioSource, manifest_sha256
from bugscout.telemetry.aggregate import policy_metrics
from bugscout.telemetry.logging import RunWriter, environment_info, new_run_id, sha256_file, utc_now
from bugscout.telemetry.scoring import catalog_sha256, load_scoring_catalog, score_episode

torch.set_num_threads(2)
ROOT = Path(__file__).resolve().parents[2]


ALGORITHMS = ("dqn", "ppo", "rppo")  # ppo = MaskablePPO (sb3-contrib), rppo = RecurrentPPO (LSTM)


def validate(model: Any, env: BugScoutEnv, scenarios: FixedScenarioSource, algo: str = "dqn",
             return_episodes: bool = False) -> Any:
    from bugscout.rl.policies import ModelPredictor

    pred = ModelPredictor(model, algo)
    fp2bug, cat = load_scoring_catalog()
    eps = []
    for sc in scenarios:
        obs, _ = env.reset(options={"scenario": sc})
        pred.reset()
        done, valid, steps = False, 0, 0
        while not done:
            a = pred.act(obs, env.action_masks())
            obs, _, term, trunc, info = env.step(int(a))
            valid += int(info["valid"])
            steps += 1
            done = term or trunc
        rec = {"actions": steps, "valid_actions": valid, "workflows_covered": len(env.hist.workflows),
               "wall_clock_s": 0.0, "scenario_public_id": sc.public.scenario_public_id}
        rec.update(score_episode("fast", sc.sealed.unseal(), [f.to_json() for f in env.findings], fp2bug, cat))
        eps.append(rec)
    return (policy_metrics(eps), eps) if return_episodes else policy_metrics(eps)


class TrainingMonitor(BaseCallback):
    def __init__(self, writer: RunWriter, val_env: BugScoutEnv, val_scenarios: FixedScenarioSource,
                 eval_freq: int, model_dir: Path, fp_ceiling: float, algo: str = "dqn") -> None:
        super().__init__()
        self.algo = algo
        self.w, self.val_env, self.val_scenarios = writer, val_env, val_scenarios
        self.eval_freq, self.model_dir, self.fp_ceiling = eval_freq, model_dir, fp_ceiling
        self.ep_return = 0.0
        self.ep_components: dict[str, float] = {}
        self.best = -1.0
        self.best_step = -1
        self.t0 = time.monotonic()

    def _on_step(self) -> bool:
        info = self.locals["infos"][0]
        self.ep_return += float(self.locals["rewards"][0])
        for k, v in info["reward_components"].items():
            self.ep_components[k] = self.ep_components.get(k, 0.0) + v
        if self.locals["dones"][0]:
            env: BugScoutEnv = self.training_env.envs[0].unwrapped  # type: ignore[attr-defined]
            self.w.append("train_episodes.jsonl", {
                "timestep": self.num_timesteps, "return": round(self.ep_return, 4),
                "verified_unique": info["verified_total"], "workflows": len(env.hist.workflows),
                "valid_fraction": round(sum(e["action_valid"] for e in env.step_events) / max(len(env.step_events), 1), 3),
                "epsilon": round(float(getattr(self.model, "exploration_rate", float("nan"))), 4),
                "components": {k: round(v, 4) for k, v in self.ep_components.items()},
            })
            self.ep_return, self.ep_components = 0.0, {}
        if self.num_timesteps % self.eval_freq == 0:
            self._validate()
        return True

    def _validate(self) -> None:
        m = validate(self.model, self.val_env, self.val_scenarios, self.algo)
        score = m["verified_unique_defects_per_100_actions"]
        rec = {"timestep": self.num_timesteps, "elapsed_s": round(time.monotonic() - self.t0, 1),
               "rss_mb": round(psutil.Process().memory_info().rss / 2**20, 1), **{k: m[k] for k in (
                   "verified_unique_defects_per_100_actions", "recall_detectable", "false_positive_rate",
                   "unmapped_verified_findings", "mean_valid_action_fraction", "mean_workflows_covered")}}
        ckpt = self.model_dir / f"step_{self.num_timesteps}.zip"
        self.model.save(ckpt)
        if score > self.best and m["false_positive_rate"] <= self.fp_ceiling:
            self.best, self.best_step = score, self.num_timesteps
            self.model.save(self.model_dir / "best.zip")
            rec["new_best"] = True
        self.w.append("validation.jsonl", rec)
        if self.verbose or True:
            print(f"  [validation @ {self.num_timesteps}] defects/100={score:.2f} recall={m['recall_detectable']} "
                  f"valid={m['mean_valid_action_fraction']} fp={m['false_positive_rate']}", flush=True)


def _make_model(algo: str, env: BugScoutEnv, cfg: dict[str, Any], seed: int) -> Any:
    p = cfg.get("ppo", {})
    common = dict(env=env, learning_rate=p.get("learning_rate", 3e-4), n_steps=p.get("n_steps", 1024),
                  batch_size=p.get("batch_size", 64), n_epochs=p.get("n_epochs", 10), gamma=p.get("gamma", 0.99),
                  gae_lambda=p.get("gae_lambda", 0.95), clip_range=p.get("clip_range", 0.2),
                  ent_coef=p.get("ent_coef", 0.01), device="cpu", verbose=0, seed=seed)
    net = list(p.get("net_arch", [64, 64]))
    if algo == "ppo":
        from sb3_contrib import MaskablePPO

        return MaskablePPO("MlpPolicy", policy_kwargs={"net_arch": net}, **common)
    from sb3_contrib import RecurrentPPO

    return RecurrentPPO("MlpLstmPolicy", policy_kwargs={"net_arch": net, "lstm_hidden_size": p.get("lstm_hidden_size", 64)},
                        **common)


def train(config_path: str, seed: int, steps: int | None, run_root: str = "artifacts/runs",
          shaping: bool = True, tag: str = "train", algo: str | None = None) -> Path:
    cfg = yaml.safe_load(Path(config_path).read_text())
    rl, qa = cfg["rl"], cfg["qa"]
    algo = algo or rl.get("algorithm", "dqn")
    if algo not in ALGORITHMS:
        raise ValueError(f"unknown algorithm {algo}")
    total = int(steps or rl["total_timesteps"])
    if float(qa.get("curiosity_reward", 0.0)):
        tag += "-curious" + ("-nobug" if float(qa["unique_verified_bug_reward"]) == 0 else "")
    run_id = new_run_id(f"{tag}-s{seed}")
    run_dir = Path(run_root) / run_id
    model_dir = run_dir / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    w = RunWriter(run_dir)
    reward = RewardConfig(qa["unique_verified_bug_reward"], qa["new_workflow_reward"],
                          qa["new_state_action_bucket_reward"], qa["action_cost"], qa["invalid_action_cost"],
                          qa["repeated_noop_cost"], shaping=shaping, curiosity=float(qa.get("curiosity_reward", 0.0)),
                          curiosity_max_scale=float(qa.get("curiosity_max_scale", 5.0)))
    env_cfg = EnvConfig(max_steps=qa["max_actions_per_episode"], reward=reward, run_id=run_id, confirm="immediate")
    env = make_fast_env(TrainScenarioSource(seed), env_cfg)
    check_env(env, warn=True, skip_render_check=True)
    val_cfg = EnvConfig(max_steps=qa["max_actions_per_episode"], reward=reward, run_id=run_id + "-val")
    val_scen = FixedScenarioSource("validation", limit=cfg.get("validation", {}).get("episodes"))
    val_env = make_fast_env(val_scen, val_cfg)

    meta = {
        "run_id": run_id, "kind": "train", "started_at": utc_now(), "seed": seed, "total_timesteps": total,
        "algorithm": {"dqn": "DQN", "ppo": "MaskablePPO", "rppo": "RecurrentPPO"}[algo], "device": "cpu",
        "shaping": shaping, "config_path": config_path, "config": cfg,
        "reward": asdict(reward), "schemas": {"env": ENV_SCHEMA_VERSION, "obs": OBS_SCHEMA_VERSION,
                                              "action": ACTION_SCHEMA_VERSION, "obs_dim": OBS_DIM},
        "splits": {"train": manifest_sha256("train"), "validation": manifest_sha256("validation")},
        "bug_catalog_sha256": catalog_sha256(),
        "environment": environment_info(),
    }
    w.write_json("manifest.json", meta)
    print(f"run {run_id}: {meta['algorithm']} seed={seed} steps={total} shaping={shaping} cpu threads={torch.get_num_threads()}",
          flush=True)
    model = _make_model(algo, env, cfg, seed) if algo != "dqn" else DQN(
        policy="MlpPolicy", env=env, learning_rate=rl["learning_rate"], buffer_size=rl["buffer_size"],
        learning_starts=rl["learning_starts"], batch_size=rl["batch_size"], gamma=rl["gamma"],
        train_freq=rl["train_freq"], gradient_steps=rl["gradient_steps"],
        target_update_interval=rl["target_update_interval"], exploration_fraction=rl["exploration_fraction"],
        exploration_initial_eps=rl["exploration_initial_eps"], exploration_final_eps=rl["exploration_final_eps"],
        policy_kwargs={"net_arch": list(rl["net_arch"])}, device="cpu", verbose=0, seed=seed,
    )
    mon = TrainingMonitor(w, val_env, val_scen, int(cfg.get("validation", {}).get("eval_freq", 5000)), model_dir,
                          float(cfg.get("validation", {}).get("max_false_positive_rate", 0.0)), algo)
    t0 = time.monotonic()
    model.learn(total_timesteps=total, callback=mon)
    wall = time.monotonic() - t0
    model.save(model_dir / "final.zip")
    if not (model_dir / "best.zip").exists():
        model.save(model_dir / "best.zip")
    meta.update({"finished_at": utc_now(), "wall_clock_s": round(wall, 1),
                 "peak_rss_mb": round(psutil.Process().memory_info().rss / 2**20, 1),
                 "best_step": mon.best_step, "best_validation_defects_per_100": mon.best,
                 "checkpoints": {p.name: sha256_file(p) for p in sorted(model_dir.glob("*.zip"))}})
    w.write_json("manifest.json", meta)
    print(json.dumps({k: meta[k] for k in ("run_id", "wall_clock_s", "peak_rss_mb", "best_step",
                                           "best_validation_defects_per_100")}), flush=True)
    try:
        from bugscout.telemetry.report import plot_training

        plot_training(run_dir)
    except Exception as e:  # plotting is a convenience, never fails a run
        print("plot failed:", e)
    return run_dir
