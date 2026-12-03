import random

import pytest

from bugscout.executors.base import StepOutcome
from bugscout.rl.actions import A
from bugscout.telemetry.scoring import NATIVE_FP
from tests.conftest import random_episode, scenario


def test_clean_app_has_only_native_findings(fast_env):
    rng = random.Random(123)
    for ep in range(120):
        random_episode(fast_env, scenario((), data_seed=ep + 1, episode_seed=ep + 100), rng)
        assert [f for f in fast_env.findings if f.fingerprint not in NATIVE_FP] == [], fast_env.render()


@pytest.mark.parametrize("bug", ["B03", "B07", "B09", "B13", "B18"])
def test_findings_map_only_to_active_bug(fast_env, bug):
    import yaml

    fps = set(yaml.safe_load(open("configs/bug_catalog.yaml"))["bugs"][bug]["fingerprints"])
    rng = random.Random(bug)
    for ep in range(60):
        random_episode(fast_env, scenario((bug,), data_seed=ep + 7, episode_seed=ep + 70), rng)
        assert {f.fingerprint for f in fast_env.findings} - set(NATIVE_FP) <= fps
        assert all(f.oracle_status == "verified" for f in fast_env.findings)


def test_harness_error_is_not_a_bug(fast_env, monkeypatch):
    fast_env.reset(options={"scenario": scenario(("B01",), data_seed=1001, episode_seed=5001)})
    ex = fast_env.runner.executor
    monkeypatch.setattr(ex, "execute", lambda a, p: StepOutcome(valid=True, params=p, harness_error="boom"))
    _, _, term, trunc, info = fast_env.step(int(A.CREATE_TASK_EMPTY_TITLE))
    assert term and not trunc and info["harness_error"] == "boom"
    assert fast_env.findings == []


def test_rejected_action_is_not_a_bug(fast_env):
    fast_env.reset(options={"scenario": scenario((), data_seed=1001, episode_seed=5001)})
    _, _, _, _, info = fast_env.step(int(A.CREATE_TASK_EMPTY_TITLE))  # correctly rejected
    assert fast_env.runner.state.modal_error and fast_env.findings == []
