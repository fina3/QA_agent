import gymnasium as gym
import numpy as np
import pytest
from gymnasium import spaces
from stable_baselines3 import DQN


class OneStep(gym.Env):
    """Optimal action is 7 (reward 1); everything else 0. A correct DQN setup must learn it."""

    observation_space = spaces.Box(0, 1, (4,), np.float32)
    action_space = spaces.Discrete(18)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        return np.zeros(4, np.float32), {}

    def step(self, a):
        return np.zeros(4, np.float32), float(a == 7), True, False, {}


@pytest.mark.slow
def test_dqn_learns_known_optimum():
    m = DQN("MlpPolicy", OneStep(), learning_starts=100, exploration_fraction=0.5, train_freq=1,
            target_update_interval=50, learning_rate=1e-3, device="cpu", seed=3)
    m.learn(3000)
    assert int(m.predict(np.zeros(4, np.float32), deterministic=True)[0]) == 7


def test_untrained_policy_not_near_perfect(fast_env):
    """Leakage check: an untrained network should not find nearly every injected bug."""
    from bugscout.scenarios import TrainScenarioSource
    m = DQN("MlpPolicy", fast_env, device="cpu", seed=1, learning_starts=10**9)
    src, found, total = TrainScenarioSource(9), 0, 0
    for _ in range(20):
        sc = src.next()
        obs, _ = fast_env.reset(options={"scenario": sc})
        done = False
        while not done:
            obs, _, t1, t2, info = fast_env.step(int(m.predict(obs, deterministic=True)[0]))
            done = t1 or t2
        found += info["verified_total"]
        total += len(sc.sealed.unseal())
    assert found / max(total, 1) < 0.5


def test_deterministic_checkpoint_replays_identically(fast_env, tmp_path):
    from tests.conftest import scenario
    m = DQN("MlpPolicy", fast_env, device="cpu", seed=4, learning_starts=50)
    m.learn(400)
    m.save(tmp_path / "m.zip")
    m2 = DQN.load(tmp_path / "m.zip", device="cpu")

    def actions(model):
        obs, _ = fast_env.reset(options={"scenario": scenario(("B03",))})
        out, done = [], False
        while not done:
            a = int(model.predict(obs, deterministic=True)[0])
            out.append(a)
            obs, _, t1, t2, _ = fast_env.step(a)
            done = t1 or t2
        return out
    assert actions(m) == actions(m2) == actions(m2)
