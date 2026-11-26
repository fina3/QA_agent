import random

import numpy as np
from stable_baselines3.common.env_checker import check_env

from bugscout.rl.actions import A
from bugscout.rl.rewards import RewardConfig, compute
from tests.conftest import random_episode, scenario


def test_check_env_passes(fast_env):
    check_env(fast_env, warn=True, skip_render_check=True)


def test_reset_is_deterministic_per_scenario(fast_env):
    o1, _ = fast_env.reset(options={"scenario": scenario(("B03",))})
    o2, _ = fast_env.reset(options={"scenario": scenario(("B07", "B09"))})
    o3, _ = fast_env.reset(options={"scenario": scenario((), data_seed=12)})
    assert np.array_equal(o1, o2)  # active bugs are invisible at reset
    assert not np.array_equal(o1, o3)


def test_fixed_seed_episode_reproducible(fast_env):
    def run():
        random_episode(fast_env, scenario(("B01", "B03", "B12")), random.Random(5))
        return [e["public_ui_state_hash"] for e in fast_env.step_events], [f.fingerprint for f in fast_env.findings]
    assert run() == run()


def test_truncation_and_termination(fast_env):
    fast_env.reset(options={"scenario": scenario()})
    for i in range(35):
        _, _, term, trunc, _ = fast_env.step(int(A.OPEN_BOARD))
        assert not term
        assert trunc == (i == 34)


def test_invalid_action_is_penalised_noop(fast_env):
    obs, _ = fast_env.reset(options={"scenario": scenario()})
    before = fast_env.runner.state
    _, r, _, _, info = fast_env.step(int(A.CLOSE_DIALOG))  # no dialog open
    assert not info["valid"] and fast_env.runner.state == before
    assert info["reward_components"]["invalid"] == -0.2


def test_reward_components_and_ablation():
    r, c = compute(RewardConfig(), valid=True, new_verified=1, new_workflow=True, new_bucket=True, noop_streak=0)
    assert c == {"new_bug": 8.0, "coverage": 0.05, "state_action": 0.01, "step_cost": -0.02, "invalid": 0.0, "noop": 0.0,
                 "curiosity": 0.0}
    r2, c2 = compute(RewardConfig(shaping=False), valid=True, new_verified=0, new_workflow=True, new_bucket=True,
                     noop_streak=3)
    assert c2["coverage"] == 0 and c2["state_action"] == 0 and c2["noop"] == -0.1


def test_duplicate_root_cause_rewarded_once(fast_env):
    fast_env.reset(options={"scenario": scenario(("B01",), data_seed=1001, episode_seed=5001)})
    total = 0
    for _ in range(4):
        _, _, _, _, info = fast_env.step(int(A.CREATE_TASK_EMPTY_TITLE))
        total += info["new_verified"]
    assert total == 1 and len(fast_env.findings) == 1


def test_info_never_enters_observation(fast_env):
    obs, _ = fast_env.reset(options={"scenario": scenario(("B01",), data_seed=1001, episode_seed=5001)})
    o_bug, *_ = fast_env.step(int(A.CREATE_TASK_EMPTY_TITLE))
    fast_env.reset(options={"scenario": scenario((), data_seed=1001, episode_seed=5001)})
    o_clean, *_ = fast_env.step(int(A.CREATE_TASK_EMPTY_TITLE))
    # the defect is visible in the UI (dialog closed vs error shown) but no oracle verdict leaks:
    diff = np.flatnonzero(o_bug != o_clean)
    from bugscout.rl.observations import FEATURE_NAMES
    assert {FEATURE_NAMES[i] for i in diff} <= {"modal_create", "modal_error", "toast_success", "toast_error",
                                                 "n_visible", "col_backlog", "badge_total", "last_changed_ui"}
