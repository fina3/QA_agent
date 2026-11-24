"""Regression cases found by real runs (kept as exact trajectories)."""
from bugscout.rl.actions import A
from bugscout.scenarios import FixedScenarioSource

# Live sealed run 20261124T040828Z_devbox-sealed-live_fe011a, coverage policy, scenario sealed-036
# (B19+B20): B20's collateral delete of a task that an *earlier* undo had restored was misnamed
# "undo.restore-fidelity.exists" (unmapped). It must be "delete.collateral-removal".
SEALED_036 = [A.OPEN_BOARD, A.OPEN_TASK_FROM_VISIBLE_LIST, A.DUPLICATE_TASK, A.OPEN_NEXT_VISIBLE_TASK,
              A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE, A.CREATE_TASK_LONG_TITLE, A.CREATE_TASK_VALID,
              A.BULK_UPDATE_TWO_TASKS, A.SEARCH_WITH_WHITESPACE, A.CREATE_TASK_EMPTY_TITLE, A.CLOSE_DIALOG,
              A.CREATE_TASK_LONG_TITLE, A.APPLY_STATUS_FILTER, A.RELOAD_AND_INSPECT, A.OPEN_BOARD,
              A.SEARCH_CASE_VARIANT, A.OPEN_TASK_FROM_VISIBLE_LIST, A.DUPLICATE_TASK, A.OPEN_NEXT_VISIBLE_TASK,
              A.EDIT_TASK_TITLE, A.SET_TASK_PRIORITY_HIGH, A.SET_TASK_STATUS_NEXT, A.DELETE_TASK_WITH_CONFIRM]


def test_sealed_036_collateral_after_old_undo(fast_runner):
    sc = next(s for s in FixedScenarioSource("sealed", allow_sealed=True) if s.public.scenario_public_id == "sealed-036")
    fast_runner.reset(sc)
    fps = set()
    for a in SEALED_036:
        fps |= {v.fingerprint for v in fast_runner.step(int(a)).violations}
    assert "undo.restore-fidelity.exists" not in fps
    assert "delete.collateral-removal" in fps
