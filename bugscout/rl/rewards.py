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
    # Curiosity (WebRLED / NGU style, arXiv 2504.19237 sec 3.5): r = w / sqrt(n_episode(s')) *
    # min(max(alpha, 1), L), alpha = global novelty of s'. 0 disables it.
    curiosity: float = 0.0
    curiosity_max_scale: float = 5.0


def compute(cfg: RewardConfig, *, valid: bool, new_verified: int, new_workflow: bool, new_bucket: bool,
            noop_streak: int, novelty: float = 0.0) -> tuple[float, dict[str, float]]:
    comp = {
        "new_bug": cfg.unique_verified_bug * new_verified,
        "coverage": (cfg.new_workflow * new_workflow) if cfg.shaping else 0.0,
        "state_action": (cfg.new_state_action_bucket * new_bucket) if cfg.shaping else 0.0,
        "step_cost": cfg.action_cost,
        "invalid": cfg.invalid_action_cost if not valid else 0.0,
        "noop": cfg.repeated_noop_cost if noop_streak >= 3 else 0.0,
        "curiosity": cfg.curiosity * novelty,
    }
    return float(sum(comp.values())), comp


def novelty(episodic_count: int, global_count: int, max_scale: float) -> float:
    """Episodic novelty modulated by global novelty (counts include the current visit, >= 1).
    Episodic term 1/sqrt(n) stays dense late in training; the global factor in [1, L] decays with
    total visits, standing in for WebRLED's autoencoder reconstruction error."""
    alpha = 1.0 + (max_scale - 1.0) / global_count ** 0.5
    return (1.0 / episodic_count ** 0.5) * min(max(alpha, 1.0), max_scale)
