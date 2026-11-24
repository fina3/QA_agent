"""Every injected template: a documented action sequence exposes it (red) and the same
sequence on the clean app reports nothing (green)."""
import pytest
import yaml

from bugscout.reachability import SEQUENCES, fast_runner_factory, find_witness

CAT = yaml.safe_load(open("configs/bug_catalog.yaml"))["bugs"]
FAST_BUGS = [b for b, m in CAT.items() if "fast" in m["detectable_in"]]


def test_catalog_has_12_plus_bugs_across_families():
    assert len(CAT) >= 12 and len({m["family"] for m in CAT.values()}) >= 6
    assert {m["severity"] for m in CAT.values()} >= {"low", "medium", "high"}
    assert set(SEQUENCES) == set(CAT)


@pytest.mark.parametrize("bug", FAST_BUGS)
def test_red_green(bug):
    w = find_witness(bug, CAT[bug]["fingerprints"], fast_runner_factory())
    assert w is not None, f"{bug} not reachable with {SEQUENCES[bug]}"
    assert set(w["red_fingerprints"]) & set(CAT[bug]["fingerprints"])
    assert w["green_fingerprints"] == []
