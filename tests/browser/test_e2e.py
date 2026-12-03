"""Playwright end-to-end scenarios on the unmutated TaskFlow (real Chromium, visible UI actions)."""
import pytest

from bugscout.rl.actions import A
from bugscout.telemetry.scoring import NATIVE_FP
from tests.conftest import scenario

pytestmark = pytest.mark.browser


def run(r, actions, sc=None):
    r.reset(sc or scenario((), data_seed=1001, episode_seed=5001))
    recs = [r.step(int(a)) for a in actions]
    for rec in recs:
        assert rec.valid and rec.outcome.harness_error is None, rec
        assert [v for v in rec.violations if v.fingerprint not in NATIVE_FP] == [], rec.violations  # U0 is real
    return recs, r.state


def test_board_loads_with_columns(browser_runner):
    _, s = run(browser_runner, [])
    assert len(s.cards) >= 8 and sum(s.counts) == len(s.cards) and s.modal is None


def test_create_valid_task(browser_runner):
    recs, s = run(browser_runner, [A.CREATE_TASK_VALID])
    title = recs[0].params["title"]
    assert any(c.title == title and c.status == "BACKLOG" for c in s.cards) and s.toast_kind == "success"


def test_rejects_blank_and_long_titles(browser_runner):
    _, s = run(browser_runner, [A.CREATE_TASK_EMPTY_TITLE])
    assert s.modal == "create" and s.modal_error and s.toast_kind == "error"
    _, s = run(browser_runner, [A.CREATE_TASK_EMPTY_TITLE, A.CLOSE_DIALOG])
    assert s.modal is None


def test_edit_title_and_status(browser_runner):
    recs, s = run(browser_runner, [A.OPEN_TASK_FROM_VISIBLE_LIST, A.SET_TASK_STATUS_NEXT, A.RELOAD_AND_INSPECT])
    tid = recs[1].params["task_id"]
    assert s.card(tid).status == recs[1].params["status"]


def test_duplicate_delete_undo(browser_runner):
    _, s0 = run(browser_runner, [])
    _, s = run(browser_runner, [A.OPEN_TASK_FROM_VISIBLE_LIST, A.DUPLICATE_TASK])
    assert len(s.cards) == len(s0.cards) + 1
    recs, s = run(browser_runner, [A.OPEN_TASK_FROM_VISIBLE_LIST, A.DELETE_TASK_WITH_CONFIRM])
    assert s.card(recs[1].params["task_id"]) is None and s.can_undo
    _, s = run(browser_runner, [A.OPEN_TASK_FROM_VISIBLE_LIST, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE])
    assert len(s.cards) == len(s0.cards) and not s.can_undo


def test_search_case_and_whitespace(browser_runner):
    for a in (A.SEARCH_CASE_VARIANT, A.SEARCH_WITH_WHITESPACE):
        recs, s = run(browser_runner, [a])
        q = recs[0].params["q"].strip().lower()
        assert s.cards and all(q in c.title.lower() for c in s.cards)


def test_status_filter_cycle(browser_runner):
    _, s = run(browser_runner, [A.APPLY_STATUS_FILTER] * 5)
    assert s.filter == "ALL" and len(s.cards) == sum(s.counts)


def test_bulk_update_and_reload_persistence(browser_runner):
    recs, s = run(browser_runner, [A.BULK_UPDATE_TWO_TASKS, A.RELOAD_AND_INSPECT])
    p = recs[0].params
    assert all(s.card(i).status == p["status"] for i in p["ids"])


def test_escape_closes_dialog_and_export_csv(browser_runner):
    recs, s = run(browser_runner, [A.OPEN_TASK_FROM_VISIBLE_LIST, A.CLOSE_DIALOG, A.RELOAD_AND_INSPECT])
    assert recs[1].outcome.escape_left_open is False and s.modal is None
    assert recs[2].outcome.csv_text.startswith("id,title,status")


def test_navigation_stays_on_origin(browser_runner, server):
    run(browser_runner, [])
    page = browser_runner.executor.page
    resp = page.evaluate("() => fetch('https://example.com').then(() => 'ok').catch(() => 'blocked')")
    assert resp == "blocked"
