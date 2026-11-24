
import pytest

from bugscout.executors.fast import FastActionExecutor, InProcessApp
from bugscout.harness import EpisodeRunner
from bugscout.rl.env import EnvConfig, make_fast_env
from bugscout.scenarios import InProcessController, PublicScenario, Scenario, SealedBugs, TrainScenarioSource


def scenario(bugs=(), data_seed=11, episode_seed=22, sid="test"):
    return Scenario(PublicScenario("test", sid, data_seed, episode_seed), SealedBugs(tuple(bugs)))


@pytest.fixture
def fast_runner():
    app = InProcessApp()
    return EpisodeRunner(InProcessController(app), FastActionExecutor(app), app)


@pytest.fixture
def fast_env():
    return make_fast_env(TrainScenarioSource(1), EnvConfig())


def random_episode(env, sc, rng):
    obs, _ = env.reset(options={"scenario": sc})
    done = False
    while not done:
        m = env.action_masks()
        a = rng.choice([i for i in range(18) if m[i]])
        obs, r, t1, t2, info = env.step(a)
        done = t1 or t2
    return env
