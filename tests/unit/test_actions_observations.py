import numpy as np

from bugscout.executors.base import CardView, PublicUIState
from bugscout.rl.actions import ACTION_NAMES, N_ACTIONS, A, make_params, valid_mask
from bugscout.rl.observations import FEATURE_NAMES, OBS_DIM, PublicHistory, build_observation


def card(i, status="BACKLOG", title="Alpha task", prio="LOW"):
    return CardView(i, status, title, prio, "Ana Ruiz", "2026-02-02", ("qa",))


def test_exactly_18_actions_in_spec_order():
    assert N_ACTIONS == 18
    assert ACTION_NAMES[0] == "OPEN_BOARD" and ACTION_NAMES[17] == "RELOAD_AND_INSPECT"
    assert ACTION_NAMES[16] == "BULK_UPDATE_TWO_TASKS"


def test_masks_from_public_state():
    empty = PublicUIState()
    m = valid_mask(empty)
    assert m[A.OPEN_BOARD] and m[A.RELOAD_AND_INSPECT] and m[A.CREATE_TASK_VALID]
    assert not m[A.OPEN_TASK_FROM_VISIBLE_LIST] and not m[A.BULK_UPDATE_TWO_TASKS] and not m[A.CLOSE_DIALOG]
    board = PublicUIState(cards=(card(1), card(2)))
    assert valid_mask(board)[A.BULK_UPDATE_TWO_TASKS]
    edit = PublicUIState(cards=(card(1),), modal="edit", modal_task_id=1)
    me = valid_mask(edit)
    assert me[A.EDIT_TASK_TITLE] and me[A.DELETE_TASK_WITH_CONFIRM] and me[A.CLOSE_DIALOG]
    assert not me[A.CREATE_TASK_VALID] and not me[A.SEARCH_CASE_VARIANT]
    create = PublicUIState(cards=(card(1),), modal="create", modal_error=True)
    assert not valid_mask(create)[A.EDIT_TASK_TITLE] and valid_mask(create)[A.CLOSE_DIALOG]
    undo = PublicUIState(can_undo=True)
    assert valid_mask(undo)[A.UNDO_LAST_DELETE] and not valid_mask(PublicUIState())[A.UNDO_LAST_DELETE]


def test_params_deterministic_and_public():
    s = PublicUIState(cards=(card(1, title="Review accessibility report"), card(2, "DONE")))
    for a in A:
        if valid_mask(s)[a]:
            assert make_params(a, s, 99, 3, -1) == make_params(a, s, 99, 3, -1)
    q = make_params(A.SEARCH_CASE_VARIANT, s, 1, 0, -1)["q"]
    assert q != q.lower() or q != q.upper()
    assert make_params(A.SEARCH_WITH_WHITESPACE, s, 1, 0, -1)["q"].startswith("  ")
    assert make_params(A.OPEN_NEXT_VISIBLE_TASK, s, 1, 0, 1)["index"] == 0  # wraps


def test_observation_shape_bounds_and_names():
    assert len(FEATURE_NAMES) == OBS_DIM
    assert not any(k in n for n in FEATURE_NAMES for k in ("bug", "knob", "mutation", "oracle", "finding"))
    extreme = PublicUIState(cards=tuple(card(i, title="x" * 999, prio="HIGH") for i in range(200)),
                            counts=(10**6, 0, 0, 10**6), modal="edit", modal_task_id=3, search="  a ",
                            filter="ALL", toast_kind="error", can_undo=True)
    for s in (PublicUIState(), extreme):
        h = PublicHistory(step=999, nav_index=10**5, consecutive_invalid=50, last_action=17, recent=[1, 2, 3])
        o = build_observation(s, h)
        assert o.shape == (OBS_DIM,) and o.dtype == np.float32
        assert np.isfinite(o).all() and (o >= 0).all() and (o <= 1).all()


def test_public_state_has_no_secret_fields():
    fields = set(PublicUIState.__dataclass_fields__)
    assert fields == set(PublicUIState.ALLOWLIST)
    assert not any(k in f for f in fields for k in ("bug", "knob", "mutation", "oracle", "secret"))
