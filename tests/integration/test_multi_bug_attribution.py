"""Multi-bug attribution on the fast adapter: random-action episodes over random 2-4-template
combinations drawn from the *whole* catalog. Every verified finding must map to a template that is
active in that episode (no cross-attribution, no unmapped verified findings), and the clean app
must produce no findings at all."""
import random

import pytest
import yaml

from bugscout.telemetry.scoring import NATIVE_FP
from tests.conftest import random_episode, scenario

CAT = yaml.safe_load(open("configs/bug_catalog.yaml"))["bugs"]
FP2BUG = {fp: b for b, m in CAT.items() for fp in m["fingerprints"]}


def test_fingerprints_map_to_exactly_one_template():
    fps = [fp for m in CAT.values() for fp in m["fingerprints"]]
    assert len(fps) == len(set(fps))


@pytest.mark.parametrize("chunk", range(4))
def test_random_multi_bug_episodes_attribute_only_active_templates(fast_env, chunk):
    rng = random.Random(f"multi-bug-attribution-{chunk}")
    found: set[str] = set()
    for _ in range(150):  # 4 x 150 = 600 episodes
        bugs = tuple(sorted(rng.sample(sorted(CAT), rng.randint(2, 4))))
        sc = scenario(bugs, data_seed=rng.randrange(1, 2**31), episode_seed=rng.randrange(1, 2**31))
        random_episode(fast_env, sc, rng)
        for f in fast_env.findings:
            if f.oracle_status != "verified" or f.fingerprint in NATIVE_FP:  # real bug of every build (U0)
                continue
            owner = FP2BUG.get(f.fingerprint)
            assert owner is not None, f"unmapped verified finding {f.fingerprint} with {bugs}: {f.steps_to_reproduce}"
            assert owner in bugs, f"{f.fingerprint} -> inactive {owner} with {bugs}: {f.steps_to_reproduce}"
            found.add(owner)
    assert len(found) >= 10  # the sweep actually exercises many templates


@pytest.mark.parametrize("split", ["sealed2", "sealed3", "sealed4", "sealed5"])
def test_held_out_templates_attribute_only_active_templates(fast_env, split):
    """Over-samples one held-out partition: every episode has 1-2 of its templates plus 1-3 others."""
    from bugscout.cli import SUITES

    pool = [b for b in SUITES[split]["pool"] if "fast" in CAT[b]["detectable_in"]]
    rng = random.Random(f"multi-bug-attribution-{split}")
    found: set[str] = set()
    for _ in range(150):
        own = rng.sample(pool, rng.randint(1, 2))
        bugs = tuple(sorted(set(own) | set(rng.sample(sorted(set(CAT) - set(own)), rng.randint(1, 3)))))
        sc = scenario(bugs, data_seed=rng.randrange(1, 2**31), episode_seed=rng.randrange(1, 2**31))
        random_episode(fast_env, sc, rng)
        for f in fast_env.findings:
            if f.oracle_status != "verified" or f.fingerprint in NATIVE_FP:  # real bug of every build (U0)
                continue
            owner = FP2BUG.get(f.fingerprint)
            assert owner is not None, f"unmapped verified finding {f.fingerprint} with {bugs}: {f.steps_to_reproduce}"
            assert owner in bugs, f"{f.fingerprint} -> inactive {owner} with {bugs}: {f.steps_to_reproduce}"
            found.add(owner)
    assert len(found & set(pool)) >= len(pool) // 2


def test_clean_app_random_episodes_have_only_native_findings(fast_env):
    """The clean app has exactly one known real bug (U0, configs/native_bugs.yaml) and nothing else."""
    rng = random.Random("multi-bug-clean")
    native = 0
    for _ in range(150):
        sc = scenario((), data_seed=rng.randrange(1, 2**31), episode_seed=rng.randrange(1, 2**31))
        random_episode(fast_env, sc, rng)
        other = [f.fingerprint for f in fast_env.findings if f.fingerprint not in NATIVE_FP]
        assert other == [], other
        native += any(f.fingerprint in NATIVE_FP for f in fast_env.findings)
    assert native > 0  # random episodes do edit tasks, so U0 must show up
