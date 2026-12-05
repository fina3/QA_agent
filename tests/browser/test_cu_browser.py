"""The generic computer-use browser acts on real Chromium and its recorded actions replay identically."""

from __future__ import annotations

from pathlib import Path

import pytest

from bugscout.scenarios import FixedScenarioSource
from bugscout.team.cu_browser import CUBrowser

pytestmark = pytest.mark.browser


def _ref(b: CUBrowser, pred) -> int:
    return next(i for i, e in enumerate(b.elements, 1) if pred(e))


def test_actions_replay_on_a_fresh_instance(tmp_path: Path) -> None:
    sc = next(iter(FixedScenarioSource("validation", limit=1)))
    b = CUBrowser(sc, tmp_path).start()
    try:
        b.observe()
        recs = []
        r = b.act({"action": "type", "ref": _ref(b, lambda e: e["label"] == "Search tasks"), "text": "zzz-none"})
        assert r["ok"], r
        recs.append(r["record"])
        b.observe()
        r = b.act({"action": "click", "ref": _ref(b, lambda e: e["label"] == "Search")})
        assert r["ok"], r
        recs.append(r["record"])
        after = b.observe(tmp_path / "a.png")["text"]
        assert (tmp_path / "a.png").exists()
        bad = b.act({"action": "click", "ref": 999})
        assert not bad["ok"] and "no element" in bad["error"]
    finally:
        b.close()
    b2 = CUBrowser(sc, tmp_path).start()
    try:
        for rec in recs:
            assert b2.perform(rec)["ok"]
        assert b2.observe()["text"] == after
    finally:
        b2.close()
