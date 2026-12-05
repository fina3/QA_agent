"""Leakage boundaries: the learner/policies never touch the bug catalog or mutation engine,
and the oracle's reference model is independent of the app implementation."""
import ast
from pathlib import Path

import pytest

from bugscout.scenarios import SealedBugs, SealedSplitError, TrainScenarioSource, load_split

ROOT = Path(__file__).resolve().parents[2]


def imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module)
    return out


@pytest.mark.parametrize("f", sorted((ROOT / "bugscout" / "rl").glob("*.py")), ids=lambda p: p.name)
def test_rl_package_never_imports_mutations(f):
    src = f.read_text()
    assert "mutation_engine" not in src and "bug_catalog.yaml" not in src
    if f.name not in ("eval.py", "train.py"):  # trusted scorers live in eval/train and use load_scoring_catalog
        assert ".unseal(" not in src
    assert not any(i.startswith("app.backend.mutation") for i in imports(f))


def test_policies_have_no_trusted_imports():
    imp = imports(ROOT / "bugscout" / "rl" / "policies.py")
    assert not any(i.startswith(("app", "bugscout.oracle", "bugscout.scenarios", "bugscout.harness")) for i in imp)


def test_reference_model_independent_of_app():
    for f in (ROOT / "bugscout" / "oracle").glob("*.py"):
        assert not any(i.startswith("app") for i in imports(f)), f


def test_public_routes_expose_no_control_or_mutation_info():
    from fastapi.testclient import TestClient

    from app.backend.routes import build_public_app
    from app.backend.state import AppState

    st = AppState()
    st.reset("s", 1, frozenset({"search_case_sensitive"}), frozenset({"escape_ignored"}))
    c = TestClient(build_public_app(st))
    paths = {r.path for r in c.app.routes}
    assert not any("control" in p or "oracle" in p or "mutation" in p for p in paths)
    blob = c.get("/api/tasks").text + c.get("/api/projects").text + c.get("/app-config.js").text
    assert "search_case_sensitive" not in blob and "B0" not in blob and "B1" not in blob


def test_control_plane_requires_token():
    from fastapi.testclient import TestClient

    from app.backend.main import build_control_app
    from app.backend.state import AppState

    c = TestClient(build_control_app(AppState(), "s3cret"))
    assert c.post("/control/reset", json={"scenario_id": "a", "seed": 1, "bug_ids": []}).status_code == 403
    assert c.get("/control/snapshot", headers={"X-Control-Token": "nope"}).status_code == 403
    ok = c.post("/control/reset", json={"scenario_id": "a", "seed": 1, "bug_ids": ["B03"]},
                headers={"X-Control-Token": "s3cret"})
    assert ok.status_code == 200 and "B03" not in ok.text
    bad = c.post("/control/reset", json={"scenario_id": "a", "seed": 1, "bug_ids": ["B99"]},
                 headers={"X-Control-Token": "s3cret"})
    assert bad.status_code == 400  # fail closed on unknown mutations


def test_sealed_split_fails_closed_and_sealed_repr():
    with pytest.raises(SealedSplitError):
        load_split("sealed")
    assert "B14" not in repr(SealedBugs(("B14",))) and "B14" not in str(SealedBugs(("B14",)))
    src = TrainScenarioSource(1)
    assert set(src.pool) == {f"B{i:02d}" for i in range(1, 11)}  # training never samples held-out templates


def test_holdout_partitions_disjoint():
    import yaml

    tr = set(load_split("train")["bug_pool"])
    va = set(load_split("validation")["bug_pool"])
    se = set(load_split("sealed", allow_sealed=True)["bug_pool"])
    assert not (tr & va) and not (tr & se) and not (va & se)
    fam = {b: m["family"] for b, m in yaml.safe_load(open(ROOT / "configs/bug_catalog.yaml"))["bugs"].items()}
    train_fams = {fam[b] for b in tr}
    assert {b for b in se if fam[b] in train_fams} and {b for b in se if fam[b] not in train_fams}


def test_sealed2_split_fails_closed_and_is_disjoint():
    import yaml

    with pytest.raises(SealedSplitError):
        load_split("sealed2")
    s2 = load_split("sealed2", allow_sealed=True)
    pool = set(s2["bug_pool"])
    assert pool == {f"B{i}" for i in range(21, 29)}
    others = set(load_split("train")["bug_pool"]) | set(load_split("validation")["bug_pool"]) \
        | set(load_split("sealed", allow_sealed=True)["bug_pool"])
    assert not (pool & others)
    assert all(set(e["bugs"]) <= pool for e in s2["episodes"])
    assert sum(1 for e in s2["episodes"] if not e["bugs"]) == 4
    cat = yaml.safe_load(open(ROOT / "configs/bug_catalog.yaml"))["bugs"]
    fast = [b for b in pool if "fast" in cat[b]["detectable_in"]]
    assert len(fast) >= 6
    assert set(s2["browser_only"]) == pool - set(fast)
    assert set().union(*map(set, s2["strata"].values())) == pool


def test_sealed3_split_fails_closed_and_is_disjoint():
    import yaml

    with pytest.raises(SealedSplitError):
        load_split("sealed3")
    s3 = load_split("sealed3", allow_sealed=True)
    pool = set(s3["bug_pool"])
    assert pool == {f"B{i}" for i in range(29, 37)}
    others = set(load_split("train")["bug_pool"]) | set(load_split("validation")["bug_pool"]) \
        | set(load_split("sealed", allow_sealed=True)["bug_pool"]) \
        | set(load_split("sealed2", allow_sealed=True)["bug_pool"])
    assert not (pool & others)
    eps = s3["episodes"]
    assert len(eps) == 40 and s3["generator_seed"] == 7331
    assert all(set(e["bugs"]) <= pool for e in eps)
    assert sum(1 for e in eps if not e["bugs"]) == 4
    assert all(2 <= len(e["bugs"]) <= 4 for e in eps if e["bugs"])
    assert set().union(*(set(e["bugs"]) for e in eps)) == pool  # every template is exercised
    cat = yaml.safe_load(open(ROOT / "configs/bug_catalog.yaml"))["bugs"]
    fast = [b for b in pool if "fast" in cat[b]["detectable_in"]]
    assert len(fast) >= 6
    assert set(s3["browser_only"]) == pool - set(fast)
    assert set().union(*map(set, s3["strata"].values())) == pool
    # the manifest is frozen: regenerating from the recorded seed reproduces it exactly
    from bugscout.cli import SUITES
    from bugscout.scenarios import generate_manifest

    s = SUITES["sealed3"]
    assert generate_manifest("sealed3", s["pool"], 40, s3["generator_seed"], s["k"], clean=s["clean"]) == eps


def test_sealed4_split_fails_closed_and_is_disjoint():
    import yaml

    with pytest.raises(SealedSplitError):
        load_split("sealed4")
    s4 = load_split("sealed4", allow_sealed=True)
    pool = set(s4["bug_pool"])
    assert pool == {f"B{i}" for i in range(37, 45)}
    others = set(load_split("train")["bug_pool"]) | set(load_split("validation")["bug_pool"]) \
        | set(load_split("sealed", allow_sealed=True)["bug_pool"]) \
        | set(load_split("sealed2", allow_sealed=True)["bug_pool"]) \
        | set(load_split("sealed3", allow_sealed=True)["bug_pool"])
    assert not (pool & others)
    eps = s4["episodes"]
    assert len(eps) == 40 and s4["generator_seed"] == 8191
    assert all(set(e["bugs"]) <= pool for e in eps)
    assert sum(1 for e in eps if not e["bugs"]) == 4
    assert all(2 <= len(e["bugs"]) <= 4 for e in eps if e["bugs"])
    assert set().union(*(set(e["bugs"]) for e in eps)) == pool  # every template is exercised
    cat = yaml.safe_load(open(ROOT / "configs/bug_catalog.yaml"))["bugs"]
    fast = [b for b in pool if "fast" in cat[b]["detectable_in"]]
    assert len(fast) >= 6
    assert set(s4["browser_only"]) == pool - set(fast)
    assert set().union(*map(set, s4["strata"].values())) == pool
    # the manifest is frozen: regenerating from the recorded seed reproduces it exactly
    from bugscout.cli import SUITES
    from bugscout.scenarios import generate_manifest

    s = SUITES["sealed4"]
    assert generate_manifest("sealed4", s["pool"], 40, s4["generator_seed"], s["k"], clean=s["clean"]) == eps


def test_sealed5_split_fails_closed_and_is_disjoint():
    import yaml

    with pytest.raises(SealedSplitError):
        load_split("sealed5")
    s5 = load_split("sealed5", allow_sealed=True)
    pool = set(s5["bug_pool"])
    assert pool == {f"B{i}" for i in range(45, 53)}
    others = set(load_split("train")["bug_pool"]) | set(load_split("validation")["bug_pool"]) \
        | set(load_split("sealed", allow_sealed=True)["bug_pool"]) \
        | set(load_split("sealed2", allow_sealed=True)["bug_pool"]) \
        | set(load_split("sealed3", allow_sealed=True)["bug_pool"]) \
        | set(load_split("sealed4", allow_sealed=True)["bug_pool"])
    assert not (pool & others)
    eps = s5["episodes"]
    assert len(eps) == 40 and s5["generator_seed"] == 6143
    assert all(set(e["bugs"]) <= pool for e in eps)
    assert sum(1 for e in eps if not e["bugs"]) == 4
    assert all(1 <= len(e["bugs"]) <= 3 for e in eps if e["bugs"])
    assert set().union(*(set(e["bugs"]) for e in eps)) == pool  # every template is exercised
    cat = yaml.safe_load(open(ROOT / "configs/bug_catalog.yaml"))["bugs"]
    fast = [b for b in pool if "fast" in cat[b]["detectable_in"]]
    assert len(fast) >= 6
    assert set(s5["browser_only"]) == pool - set(fast)
    assert set().union(*map(set, s5["strata"].values())) == pool
    # the manifest is frozen: regenerating from the recorded seed reproduces it exactly
    from bugscout.cli import SUITES
    from bugscout.scenarios import generate_manifest

    s = SUITES["sealed5"]
    assert generate_manifest("sealed5", s["pool"], 40, s5["generator_seed"], s["k"], clean=s["clean"]) == eps
