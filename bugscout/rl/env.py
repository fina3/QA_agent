"""Gymnasium environment. The policy sees only ``observation``; oracle-derived numbers live in
``info`` for loggers/callbacks and are never concatenated into the observation."""

from __future__ import annotations

import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from bugscout.harness import EpisodeRunner, describe_step, replay_prefix
from bugscout.oracle.findings import Finding, make_finding
from bugscout.rl.actions import ACTION_NAMES, CATEGORY, N_ACTIONS, A
from bugscout.rl.observations import OBS_DIM, PublicHistory, build_observation, state_bucket
from bugscout.rl.rewards import RewardConfig, compute, novelty
from bugscout.scenarios import Scenario, ScenarioSource

ENV_SCHEMA_VERSION = 1


@dataclass
class EnvConfig:
    max_steps: int = 35
    obs_dim: int = OBS_DIM
    confirm: str = "immediate"        # immediate (fast replay) | deferred (end of episode) | none
    wall_clock_cap_s: float = 120.0   # operational cap; browser episode budget per spec
    reward: RewardConfig = field(default_factory=RewardConfig)
    run_id: str = "adhoc"
    env_version: str = "taskflow-1/env-1"
    artifact_dir: str | None = None   # screenshots at finding points (browser adapter)


class BugScoutEnv(gym.Env):
    metadata = {"render_modes": ["ansi"]}  # noqa: RUF012 (gymnasium API)

    def __init__(self, runner: EpisodeRunner, scenarios: ScenarioSource, config: EnvConfig,
                 make_replay_runner: Callable[[], EpisodeRunner] | None = None) -> None:
        super().__init__()
        self.runner = runner
        self.scenarios = scenarios
        self.config = config
        self.make_replay_runner = make_replay_runner
        self.action_space = spaces.Discrete(N_ACTIONS)
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(config.obs_dim,), dtype=np.float32)
        self.hist = PublicHistory(max_steps=config.max_steps)
        self.scenario: Scenario | None = None
        self.episode_id = ""
        self.findings: list[Finding] = []
        self.step_events: list[dict[str, Any]] = []
        self._seen: set[str] = set()
        self._verified: set[str] = set()
        self._t0 = 0.0
        self._steps_text: list[str] = []
        self.episode_counter = 0

    # ------------------------------------------------------------------ gym API
    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        self.scenario = (options or {}).get("scenario") or self.scenarios.next()
        self.episode_counter += 1
        self.episode_id = f"ep-{uuid.uuid4().hex[:10]}"
        state = self.runner.reset(self.scenario)
        self.hist = PublicHistory(max_steps=self.config.max_steps)
        self.findings, self.step_events, self._steps_text = [], [], []
        self._seen, self._verified = set(), set()
        self._ep_counts: dict[bytes, int] = {}
        self._t0 = time.monotonic()
        return build_observation(state, self.hist), {"episode_id": self.episode_id,
                                                     "scenario_public_id": self.scenario.public.scenario_public_id}

    def action_masks(self) -> np.ndarray:
        """Public validity mask (used by baselines; vanilla SB3 DQN does not consume it)."""
        return np.asarray(self.runner.mask(), dtype=bool)

    def step(self, action: int) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        assert self.scenario is not None
        action = int(action)
        t0 = time.perf_counter()
        rec = self.runner.step(action)
        h = self.hist
        before, after = rec.state_before, rec.state_after
        assert before is not None and after is not None
        changed = before.digest() != after.digest()
        harness_error = rec.outcome.harness_error if rec.outcome else None
        self._steps_text.append(describe_step(rec))

        # findings: dedupe by fingerprint within the episode, confirm by replay
        new_verified = 0
        for v in rec.violations:
            if v.fingerprint in self._seen:
                continue
            self._seen.add(v.fingerprint)
            f = make_finding(v, finding_id=f"{self.episode_id}-f{len(self.findings):02d}", run_id=self.config.run_id,
                             episode_id=self.episode_id, step=rec.step_index, steps=list(self._steps_text),
                             executor=self.runner.executor.kind, env_version=self.config.env_version)
            shot = getattr(self.runner.executor, "screenshot", None)
            if shot is not None and self.config.artifact_dir:
                try:
                    f.screenshot_path = shot(f"{self.config.artifact_dir}/screenshots/{f.finding_id}.png")
                except Exception:  # evidence capture must not break the episode
                    f.screenshot_path = None
            if self.config.confirm == "immediate" and self.make_replay_runner is not None:
                fps = replay_prefix(self.make_replay_runner, self.scenario, list(self.runner.actions))
                f.reproduction_attempts = 1
                f.reproduction_successes = int(fps is not None and v.fingerprint in fps)
                f.oracle_status = "verified" if f.reproduction_successes else "unconfirmed"
                if f.oracle_status == "verified":
                    new_verified += 1
                    self._verified.add(v.fingerprint)
            self.findings.append(f)

        # coverage bookkeeping (public)
        new_workflow = new_bucket = False
        if rec.valid:
            prev_cat = CATEGORY[A(h.recent[-1])] if h.recent else -1
            wf = (prev_cat, action)
            new_workflow = wf not in h.workflows
            h.workflows.add(wf)
            bk = (*state_bucket(before), action)
            new_bucket = bk not in h.buckets
            h.buckets.add(bk)
            h.recent.append(action)
            h.actions_used.add(action)
            h.categories_used.add(CATEGORY[A(action)])
            h.consecutive_invalid = 0
            h.noop_streak = 0 if changed else h.noop_streak + 1
            if action == A.OPEN_TASK_FROM_VISIBLE_LIST or action == A.OPEN_NEXT_VISIBLE_TASK:
                h.nav_index = int(rec.params["index"])
            elif action in (A.OPEN_BOARD, A.RELOAD_AND_INSPECT):
                h.nav_index = -1
        else:
            h.consecutive_invalid += 1
            h.noop_streak += 1
        h.reload_changed = action == A.RELOAD_AND_INSPECT and rec.valid and before.cards != after.cards
        h.last_action, h.last_valid, h.last_changed = action, rec.valid, changed
        h.step += 1

        obs = build_observation(after, h)
        nov = 0.0
        if self.config.reward.curiosity:
            from bugscout.rl.policies import public_state_key

            key = public_state_key(obs)
            self._ep_counts[key] = self._ep_counts.get(key, 0) + 1
            gc = getattr(self, "_global_counts", None)
            if gc is None:
                gc = self._global_counts = {}
            gc[key] = gc.get(key, 0) + 1
            nov = novelty(self._ep_counts[key], gc[key], self.config.reward.curiosity_max_scale)
        reward, comp = compute(self.config.reward, valid=rec.valid, new_verified=new_verified,
                               new_workflow=new_workflow, new_bucket=new_bucket, noop_streak=h.noop_streak,
                               novelty=nov)
        terminated = harness_error is not None  # infrastructure fault: episode cannot continue
        truncated = (h.step >= self.config.max_steps or
                     (time.monotonic() - self._t0) > self.config.wall_clock_cap_s) and not terminated
        elapsed = (time.perf_counter() - t0) * 1000
        event = {
            "episode_id": self.episode_id, "scenario_public_id": self.scenario.public.scenario_public_id,
            "step_index": rec.step_index, "action_id": action, "action_name": ACTION_NAMES[action],
            "action_valid": rec.valid, "reward": round(reward, 4),
            "reward_components": {k: round(x, 4) for k, x in comp.items() if x},
            "terminated": terminated, "truncated": truncated, "elapsed_ms": round(elapsed, 2),
            "public_ui_state_hash": after.digest(), "verified_findings_count": len(self._verified),
            "harness_error": harness_error, "trace_ref": None,
        }
        self.step_events.append(event)
        info = {"episode_id": self.episode_id, "valid": rec.valid, "reward_components": comp,
                "new_verified": new_verified, "verified_total": len(self._verified),
                "harness_error": harness_error}
        return obs, reward, terminated, truncated, info

    def finalize_episode(self) -> list[Finding]:
        """Deferred confirmation (browser): reset the app and replay each candidate's action prefix."""
        if self.config.confirm != "deferred" or self.scenario is None:
            return self.findings
        actions = list(self.runner.actions)
        self.runner.confirming = True  # passive observers ignore confirmation replays
        try:
            for f in self.findings:
                if f.oracle_status != "candidate":
                    continue
                prefix = actions[: f.step_index + 1]
                fps = replay_prefix(lambda: self.runner, self.scenario, prefix, close=False)
                f.reproduction_attempts = 1
                f.reproduction_successes = int(fps is not None and f.fingerprint in fps)
                f.oracle_status = "verified" if f.reproduction_successes else "unconfirmed"
        finally:
            self.runner.confirming = False
        return self.findings

    def render(self) -> str:  # type: ignore[override]
        return "\n".join(self._steps_text)

    def close(self) -> None:
        self.runner.executor.close()


def make_fast_env(scenarios: ScenarioSource, config: EnvConfig | None = None) -> BugScoutEnv:
    from bugscout.executors.fast import FastActionExecutor, InProcessApp
    from bugscout.scenarios import InProcessController

    def make_runner() -> EpisodeRunner:
        app = InProcessApp()
        return EpisodeRunner(InProcessController(app), FastActionExecutor(app), app)

    return BugScoutEnv(make_runner(), scenarios, config or EnvConfig(), make_replay_runner=make_runner)
