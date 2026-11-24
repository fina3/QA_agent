"""Reward wrapper. Reads verified-finding counts from the trusted harness; never exposes them to
the policy's observation. All components are logged separately."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RewardConfig:
    unique_verified_bug: float = 8.0
    new_workflow: float = 0.05
    new_state_action_bucket: float = 0.01
    action_cost: float = -0.02
    invalid_action_cost: float = -0.20
    repeated_noop_cost: float = -0.10
    shaping: bool = True  # False = shaping ablation (bug reward + costs only)


def compute(cfg: RewardConfig, *, valid: bool, new_verified: int, new_workflow: bool, new_bucket: bool,
            noop_streak: int) -> tuple[float, dict[str, float]]:
    comp = {
        "new_bug": cfg.unique_verified_bug * new_verified,
        "coverage": (cfg.new_workflow * new_workflow) if cfg.shaping else 0.0,
        "state_action": (cfg.new_state_action_bucket * new_bucket) if cfg.shaping else 0.0,
        "step_cost": cfg.action_cost,
        "invalid": cfg.invalid_action_cost if not valid else 0.0,
        "noop": cfg.repeated_noop_cost if noop_streak >= 3 else 0.0,
    }
    return float(sum(comp.values())), comp
