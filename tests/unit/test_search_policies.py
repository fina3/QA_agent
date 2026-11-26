"""State-graph explorer and checklist+explorer hybrid: valid, deterministic, public-only."""

import numpy as np

from bugscout.rl.policies import CHECKLIST, HeuristicPolicy, HybridPolicy, StateGraphExplorer, make_policy, public_state_key
from tests.conftest import scenario


def _episode(env, policy, sc):
    obs, _ = env.reset(options={"scenario": sc})
    policy.reset(sc.public.episode_seed)
    acts, done = [], False
    while not done:
        m = env.action_masks()
        a = policy.act(obs, m)
        assert m[a], "policy chose an invalid action"
        acts.append(a)
        obs, _, t1, t2, _ = env.step(a)
        done = t1 or t2
    return acts


def test_explorer_valid_and_deterministic(fast_env):
    sc = scenario(("B03", "B09"))
    a1 = _episode(fast_env, make_policy("explore", seed=7), sc)
    a2 = _episode(fast_env, make_policy("explore", seed=7), sc)
    assert a1 == a2 and len(a1) == 35


def test_explorer_prefers_untried_edges_and_avoids_noops(fast_env):
    acts = _episode(fast_env, StateGraphExplorer(7), scenario(()))
    assert len(set(acts)) >= 14  # broad coverage of the 18 actions within one budget
    runs = max(len(list(g)) for _, g in __import__("itertools").groupby(acts))
    assert runs <= 2  # no long repetition of the same action (W_CHAIN = 0)


def test_hybrid_runs_checklist_then_explores(fast_env):
    sc = scenario(("B05",), data_seed=13, episode_seed=29)
    hyb = _episode(fast_env, HybridPolicy(7), sc)
    heur = _episode(fast_env, HeuristicPolicy(7), sc)
    h = HybridPolicy(7)
    _episode(fast_env, h, sc)
    assert len(h.explorer.prev) == 35  # the explorer saw every step, including the checklist phase
    n_check = next(i for i in range(35) if hyb[i] != heur[i]) if hyb != heur else 35
    assert n_check >= len(CHECKLIST) - 2  # identical to the checklist through the checklist phase


def test_state_key_ignores_history_features(fast_env):
    obs, _ = fast_env.reset(options={"scenario": scenario(())})
    o2 = obs.copy()
    o2[-10:] = 1.0  # history/progress features
    assert public_state_key(obs) == public_state_key(o2)
    assert isinstance(public_state_key(np.zeros_like(obs)), bytes)


def test_ppo_variants_train_and_act(fast_env, tmp_path):
    """MaskablePPO honours the public mask; RecurrentPPO carries LSTM state across steps."""
    from sb3_contrib import MaskablePPO, RecurrentPPO

    from bugscout.rl.policies import PPOPolicy

    for algo, cls, pol in (("ppo", MaskablePPO, "MlpPolicy"), ("rppo", RecurrentPPO, "MlpLstmPolicy")):
        m = cls(pol, fast_env, n_steps=64, batch_size=32, n_epochs=1, seed=1, device="cpu")
        m.learn(128)
        path = tmp_path / f"{algo}.zip"
        m.save(path)
        p = PPOPolicy(str(path), algo)
        acts = _episode(fast_env, p, scenario(("B03",))) if algo == "ppo" else None
        if algo == "rppo":
            obs, _ = fast_env.reset(options={"scenario": scenario(("B03",))})
            p.reset(0)
            p.act(obs, fast_env.action_masks())
            assert p.pred.state is not None and not p.pred.start
        else:
            assert len(acts) == 35  # _episode asserts every chosen action was valid


def test_curiosity_novelty_decays_episodic_and_global():
    from bugscout.rl.rewards import novelty

    assert novelty(1, 1, 5.0) == 5.0                 # brand-new state: full bonus
    assert novelty(4, 1, 5.0) == 2.5                 # revisited in-episode: 1/sqrt(n)
    assert novelty(1, 10_000, 5.0) < 1.05            # globally familiar: factor clipped near 1, not 0
    assert novelty(1, 10_000, 5.0) >= 1.0


def test_curiosity_reward_reaches_env_and_is_off_by_default():
    from bugscout.rl.env import EnvConfig, make_fast_env
    from bugscout.rl.rewards import RewardConfig
    from bugscout.scenarios import FixedScenarioSource

    for cur in (0.0, 0.2):
        env = make_fast_env(FixedScenarioSource("validation", limit=2), EnvConfig(reward=RewardConfig(curiosity=cur)))
        env.reset(seed=0)
        mask = env.action_masks()
        _, _, _, _, info = env.step(int(np.flatnonzero(mask)[0]))
        assert (info["reward_components"]["curiosity"] > 0) == (cur > 0)


def test_temperature_sampler_valid_deterministic_and_greedy_limit(tmp_path):
    from sb3_contrib import MaskablePPO
    from stable_baselines3 import DQN

    from bugscout.rl.env import make_fast_env
    from bugscout.rl.policies import TemperatureSampler
    from bugscout.scenarios import FixedScenarioSource

    env = make_fast_env(FixedScenarioSource("validation", limit=2))
    for algo, cls in (("dqn", DQN), ("ppo", MaskablePPO)):
        path = tmp_path / f"{algo}.zip"
        cls("MlpPolicy", env, device="cpu", seed=0).save(path)
        obs, _ = env.reset(seed=0)
        mask = env.action_masks()
        runs = []
        for _ in range(2):
            s = TemperatureSampler(str(path), algo, 1.0, seed=7)
            s.reset(42)
            runs.append([s.act(obs, mask) for _ in range(20)])
        assert runs[0] == runs[1] and all(mask[a] for a in runs[0])       # seeded + only valid actions
        cold = TemperatureSampler(str(path), algo, 1e-4, seed=7)
        sc = cold.scores(obs, mask)
        best = int(np.flatnonzero(mask)[np.argmax(sc[mask])])
        assert all(cold.act(obs, mask) == best for _ in range(10))        # T -> 0 is greedy over valid
