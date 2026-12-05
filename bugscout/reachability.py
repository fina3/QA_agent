"""Reachability: for every bug template, a documented sequence of the approved semantic actions
that exposes it (red), and the same sequence on the clean app that does not (green).

Some actions draw parameters from the episode RNG (e.g. which long-title length is typed), so
the witness search scans episode/data seeds for one where the documented sequence applies, and
records it. Trusted tooling: it enables mutations directly.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bugscout.harness import EpisodeRunner
from bugscout.rl.actions import A
from bugscout.scenarios import PublicScenario, Scenario, SealedBugs

O, N, C = A.OPEN_TASK_FROM_VISIBLE_LIST, A.OPEN_NEXT_VISIBLE_TASK, A.CLOSE_DIALOG
SEQUENCES: dict[str, list[A]] = {
    "B01": [A.CREATE_TASK_EMPTY_TITLE],
    "B02": [A.CREATE_TASK_LONG_TITLE],
    "B03": [A.SEARCH_CASE_VARIANT],
    "B04": [A.SEARCH_WITH_WHITESPACE],
    "B05": [A.APPLY_STATUS_FILTER] * 5,
    "B06": [O, A.SET_TASK_PRIORITY_HIGH, A.RELOAD_AND_INSPECT],
    "B07": [O, A.SET_TASK_STATUS_NEXT, A.RELOAD_AND_INSPECT],
    "B08": [A.BULK_UPDATE_TWO_TASKS],
    "B09": [O, A.DELETE_TASK_WITH_CONFIRM],
    "B10": [O, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE],
    "B11": [O, A.DUPLICATE_TASK],
    "B12": [A.CREATE_TASK_VALID],
    "B13": [A.CREATE_TASK_VALID, A.RELOAD_AND_INSPECT],
    "B14": [A.CREATE_TASK_LONG_TITLE],
    "B15": [A.CREATE_TASK_EMPTY_TITLE],
    "B16": [O, C],
    "B17": [O, A.EDIT_TASK_TITLE],
    "B18": [A.APPLY_STATUS_FILTER, A.APPLY_STATUS_FILTER, O, A.SET_TASK_PRIORITY_HIGH],
    "B19": [O, A.DELETE_TASK_WITH_CONFIRM],
    "B20": [O, A.DUPLICATE_TASK, O, A.DELETE_TASK_WITH_CONFIRM],
    # sealed2
    "B21": [O, A.DELETE_TASK_WITH_CONFIRM, O, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE],
    "B22": [O, A.SET_TASK_PRIORITY_HIGH, O, A.DUPLICATE_TASK],
    "B23": [A.SEARCH_CASE_VARIANT],
    "B24": [A.APPLY_STATUS_FILTER] * 3 + [O, A.SET_TASK_STATUS_NEXT],
    "B25": [A.APPLY_STATUS_FILTER, A.OPEN_BOARD],
    "B26": [A.RELOAD_AND_INSPECT],
    "B27": [O, A.SET_TASK_PRIORITY_HIGH, A.BULK_UPDATE_TWO_TASKS],
    "B28": [A.SEARCH_CASE_VARIANT, O, C],
    # sealed3
    "B29": [O, A.EDIT_TASK_TITLE],
    "B30": [O, A.DELETE_TASK_WITH_CONFIRM, O, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE],
    "B31": [O, A.SET_TASK_PRIORITY_HIGH, A.OPEN_BOARD],
    "B32": [A.CREATE_TASK_VALID],
    "B33": [A.CREATE_TASK_LONG_TITLE, A.RELOAD_AND_INSPECT],
    "B34": [A.APPLY_STATUS_FILTER],
    "B35": [O, A.SET_TASK_PRIORITY_HIGH, N, A.SET_TASK_STATUS_NEXT],
    "B36": [A.CREATE_TASK_EMPTY_TITLE, C],
    # sealed4
    "B37": [A.CREATE_TASK_LONG_TITLE, O, A.EDIT_TASK_TITLE],
    "B38": [O, A.SET_TASK_PRIORITY_HIGH, O, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE],
    "B39": [A.APPLY_STATUS_FILTER, A.CREATE_TASK_VALID],
    "B40": [A.CREATE_TASK_VALID],
    "B41": [O, A.SET_TASK_PRIORITY_HIGH, A.RELOAD_AND_INSPECT],
    "B42": [O, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE],
    "B43": [A.BULK_UPDATE_TWO_TASKS, A.BULK_UPDATE_TWO_TASKS],
    "B44": [A.CREATE_TASK_VALID],
    # sealed5
    "B45": [O, A.EDIT_TASK_TITLE],
    "B46": [A.BULK_UPDATE_TWO_TASKS],
    "B47": [A.SEARCH_CASE_VARIANT],
    "B48": [O, A.DELETE_TASK_WITH_CONFIRM, A.UNDO_LAST_DELETE],
    "B49": [A.RELOAD_AND_INSPECT],
    "B50": [O, A.DUPLICATE_TASK],
    "B51": [A.APPLY_STATUS_FILTER] * 4 + [O, A.DELETE_TASK_WITH_CONFIRM],
    "B52": [A.CREATE_TASK_VALID],
}


def _run(make_runner: Callable[[], EpisodeRunner], sc: Scenario, seq: list[A]) -> list[set[str]]:
    r = make_runner()
    try:
        r.reset(sc)
        return [{v.fingerprint for v in r.step(int(a)).violations} for a in seq]
    finally:
        r.executor.close()


def _native() -> set[str]:
    from bugscout.telemetry.scoring import NATIVE_FP

    return set(NATIVE_FP)


NATIVE = _native()


def find_witness(bug: str, expected: list[str], make_runner: Callable[[], EpisodeRunner],
                 tries: int = 200) -> dict[str, Any] | None:
    seq = SEQUENCES[bug]
    for k in range(1, tries + 1):
        pub = PublicScenario("reach", f"reach-{bug}", 1000 + k, 5000 + k)
        red = _run(make_runner, Scenario(pub, SealedBugs((bug,))), seq)
        hit = set().union(*red) & set(expected)
        if not hit:
            continue
        green = _run(make_runner, Scenario(pub, SealedBugs(())), seq)
        if any(g - NATIVE for g in green):  # native bugs (U0) are real in every build, so allowed in green
            continue
        return {"bug": bug, "sequence": [a.name for a in seq], "data_seed": pub.data_seed,
                "episode_seed": pub.episode_seed, "red_fingerprints": sorted(set().union(*red)),
                "green_fingerprints": []}
    return None


def fast_runner_factory() -> Callable[[], EpisodeRunner]:
    from bugscout.executors.fast import FastActionExecutor, InProcessApp
    from bugscout.scenarios import InProcessController

    def mk() -> EpisodeRunner:
        app = InProcessApp()
        return EpisodeRunner(InProcessController(app), FastActionExecutor(app), app)

    return mk


def check_split(split: str, out: str = "artifacts/reports/reachability.json") -> bool:
    from app.backend.mutation_engine import load_catalog
    from bugscout.scenarios import load_split

    cat = load_catalog()
    pool = load_split(split, allow_sealed=True).get("bug_pool", [])
    results, ok = [], True
    mk = fast_runner_factory()
    for b in pool:
        if "fast" not in cat[b]["detectable_in"]:
            results.append({"bug": b, "status": "browser-only (see tests/browser/test_reachability_browser.py)"})
            print(f"{b}: browser-only - verified by the browser reachability test")
            continue
        w = find_witness(b, cat[b]["fingerprints"], mk)
        ok &= w is not None
        results.append(w or {"bug": b, "status": "NOT REACHED"})
        print(f"{b}: {'reached ' + str(w['sequence']) + ' seeds=' + str((w['data_seed'], w['episode_seed'])) if w else 'NOT REACHED'}")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(results, indent=2))
    return ok
