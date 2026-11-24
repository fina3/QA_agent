import csv
import io

from fastapi.testclient import TestClient

from app.backend.routes import build_public_app
from app.backend.state import AppState
from bugscout.rl.actions import A
from tests.conftest import scenario


def test_reset_gives_clean_identical_state(fast_runner):
    sc = scenario(("B09",))
    fast_runner.reset(sc)
    snap0 = fast_runner.probe.snapshot()
    for a in (A.CREATE_TASK_VALID, A.OPEN_TASK_FROM_VISIBLE_LIST, A.DELETE_TASK_WITH_CONFIRM):
        fast_runner.step(int(a))
    assert fast_runner.probe.snapshot() != snap0
    fast_runner.reset(sc)
    assert fast_runner.probe.snapshot() == snap0
    fast_runner.reset(scenario(()))  # no carry-over of the previous episode's mutations
    assert fast_runner.executor.app.svc().knobs == frozenset()


def test_unicode_emoji_punctuation_whitespace_roundtrip():
    st = AppState()
    st.reset("u", 3, frozenset(), frozenset())
    c = TestClient(build_public_app(st))
    titles = ['Ünïcödé QA sweep ✓', 'Emoji pass 🚀 launch', 'Fix login, then "deploy"', "  padded title  ", "x" * 200]
    ids = []
    for t in titles:
        r = c.post("/api/tasks", json={"title": t, "tags": ["a,b", "c"]})
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
        assert r.json()["title"] == t.strip()
    assert c.post("/api/tasks", json={"title": "   "}).status_code == 422
    assert c.post("/api/tasks", json={"title": "y" * 201}).status_code == 422
    rows = list(csv.reader(io.StringIO(c.get("/api/tasks/export.csv").text)))
    exported = {r[1] for r in rows[1:]}
    assert {t.strip() for t in titles} <= exported
    hits = c.get("/api/tasks", params={"q": "  ünïcödé  "}).json()["tasks"]
    assert [h["title"] for h in hits] == ["Ünïcödé QA sweep ✓"]


def test_persisted_mismatch_caught_after_reload(fast_runner):
    from bugscout.reachability import SEQUENCES
    fast_runner.reset(scenario(("B07",), data_seed=1001, episode_seed=5001))
    recs = [fast_runner.step(int(a)) for a in SEQUENCES["B07"]]
    assert [bool(r.violations) for r in recs] == [False, False, True]  # invisible until reload
    assert recs[-1].violations[0].fingerprint == "edit.persistence.status"
