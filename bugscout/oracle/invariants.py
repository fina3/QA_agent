"""Compare what the UI showed with what the reference contract says it should show, and localise
any discrepancy to one product contract with read-only probes of the public API.

A violation is reported only when an *observed* public output (board, toast, dialog, CSV,
geometry) disagrees with the contract. Probes are used only to explain an observed discrepancy,
never to find defects the UI did not show.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from bugscout.executors.base import STATUSES, PublicUIState, StepOutcome, TrustedProbe

from .fingerprinting import field_fingerprint, search_fingerprint
from .reference_model import FIELDS, PROJECT, RANK, ReferenceModel, csv_rows_for, parse_csv, title_verdict


@dataclass
class Violation:
    fingerprint: str
    summary: str
    expected: str
    actual: str
    task_ids: list[int] = field(default_factory=list)


def _cards_as_dicts(s: PublicUIState) -> list[dict[str, Any]]:
    return [{"id": c.id, "title": c.title, "status": c.status, "priority": c.priority, "assignee": c.assignee,
             "due_date": c.due_date, "tags": list(c.tags)} for c in s.cards]


def _by_id(rows: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {int(r["id"]): r for r in rows}


EDIT_FIELD = {"EDIT_TASK_TITLE": "title", "SET_TASK_STATUS_NEXT": "status", "SET_TASK_PRIORITY_HIGH": "priority"}


def diagnose(action: str, params: dict[str, Any], exp: dict[str, Any], ref: ReferenceModel,
             obs: PublicUIState, outcome: StepOutcome, probe: TrustedProbe,
             pre_snapshot: dict[str, Any] | None = None,
             prev_cards: list[dict[str, Any]] | None = None) -> tuple[list[Violation], bool]:
    """Returns (violations, mismatch_seen). ``ref`` is the reference *after* applying the action."""
    out: list[Violation] = []
    mismatch = False
    if action == "UNDO_LAST_DELETE" and pre_snapshot is not None:
        ref.server.note_undo_preimage(pre_snapshot)

    # 1. keyboard contract (only the browser adapter can observe this)
    if action == "CLOSE_DIALOG" and outcome.escape_left_open:
        out.append(Violation("keyboard.escape-closes-dialog", "Escape did not close the dialog",
                             "dialog closed after Escape", "dialog still open after Escape"))

    # 2. layout contract (browser only: DOM geometry)
    if outcome.overflow_ids:
        out.append(Violation("layout.card-title-overflow", "Task title overflows its card",
                             "title wraps inside the card", f"overflow on {list(outcome.overflow_ids)}",
                             list(outcome.overflow_ids)))

    # 3. validation contract for writes with a title (an edit dialog re-sends a title the user typed
    #    earlier in the same dialog with every later Save, so those saves are title writes too)
    title = params.get("title") if action in ("CREATE_TASK_VALID", "CREATE_TASK_EMPTY_TITLE",
                                              "CREATE_TASK_LONG_TITLE", "EDIT_TASK_TITLE") else None
    if action in EDIT_FIELD and title is None:
        typed = ref.client.draft.get("title")
        if typed is not None and typed != ref.client.original.get("title"):
            title = typed
    if exp["accepted"] is not None and title is not None:
        observed_accepted = obs.modal is None
        if observed_accepted != exp["accepted"]:
            verdict = title_verdict(title)
            kind = "create" if action.startswith("CREATE") else "edit"
            fp = f"validation.title-{verdict}.{kind}"
            out.append(Violation(fp, f"Title ({verdict}) was {'accepted' if observed_accepted else 'rejected'} on {kind}",
                                 "rejected" if not exp["accepted"] else "accepted",
                                 "accepted" if observed_accepted else "rejected"))
            return out, True

    # 4. notification contract (Escape, like any other action, dismisses the toast)
    if obs.toast_kind != exp["toast"]:
        mismatch = True
        if action == "CLOSE_DIALOG":
            out.append(Violation("keyboard.escape-dismisses-toast", "Toast still shown after Escape",
                                 f"toast={exp['toast']}", f"toast={obs.toast_kind}"))
        else:
            out.append(Violation("notify.toast-matches-outcome", "Toast does not match the save outcome",
                                 f"toast={exp['toast']}", f"toast={obs.toast_kind}"))

    # 5. export contract
    if outcome.csv_text is not None:
        # internal consistency: the export must round-trip to the server's own stored live data
        rows = parse_csv(outcome.csv_text)
        want = csv_rows_for(_stored_live_rows(probe.snapshot()))
        if rows != want:
            mismatch = True
            out += _export_violations(rows, want)

    # 5b. view state: the board shows the search/filter the user chose (Escape changes nothing)
    view = _view_state_violations(action, obs, ref)
    if view:
        return out + view, True

    # 5c. undo availability: the Undo control is offered exactly while the contract allows an undo
    if obs.can_undo != ref.client.can_undo:
        mismatch = True
        out.append(Violation("client.undo-availability", "Undo availability does not match the undo history",
                             f"can_undo={ref.client.can_undo}", f"can_undo={obs.can_undo}"))

    # 6. board contract
    exp_cards = ref.expected_cards()
    obs_cards = _cards_as_dicts(obs)
    exp_counts = tuple(ref.client.counts.get(s, 0) for s in STATUSES)
    if exp_cards == obs_cards and exp_counts == obs.counts and obs.modal == ref.client.modal \
            and obs.can_undo == ref.client.can_undo:
        return out, mismatch
    mismatch = True
    out += _localise(action, params, ref, obs, exp_cards, obs_cards, exp_counts, probe, pre_snapshot, prev_cards)
    return out, mismatch


def _stored_live_rows(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    """Live rows of the project under test, from the trusted snapshot."""
    return [r for r in snapshot.get("tasks", []) if r.get("project_id", PROJECT) == PROJECT and not r.get("deleted")]


def _export_violations(rows: list[list[str]] | None, want: list[list[str]]) -> list[Violation]:
    """Row membership (which tasks are exported) is checked separately from field fidelity, which is
    named per column. A file that does not parse into well-formed rows fails the round-trip contract."""
    header = want[0]
    if rows and rows[0] == header and all(len(r) == len(header) for r in rows[1:]):
        out: list[Violation] = []
        want_by = {r[0]: r for r in want[1:]}
        got_by = {r[0]: r for r in rows[1:]}
        if set(got_by) != set(want_by) or len(got_by) != len(rows) - 1:
            out.append(Violation("export.row-membership.id", "Export rows are not the project's live tasks",
                                 f"ids {sorted(want_by)}",
                                 f"extra {sorted(set(got_by) - set(want_by))}, "
                                 f"missing {sorted(set(want_by) - set(got_by))}"))
        for k, name in enumerate(header[1:], start=1):
            bad = sorted((i for i in set(got_by) & set(want_by) if got_by[i][k] != want_by[i][k]), key=int)
            if bad:
                out.append(Violation(f"export.field-fidelity.{name}", f"Exported {name} differs from the stored value",
                                     repr(want_by[bad[0]][k]), repr(got_by[bad[0]][k]), [int(i) for i in bad]))
        if out:
            return out
    return [Violation("export.csv-roundtrip", "Exported CSV does not round-trip",
                      f"{len(want) - 1} rows matching task data",
                      f"{(len(rows) - 1) if rows else 'unparseable'} rows / field mismatch")]


def _view_state_violations(action: str, obs: PublicUIState, ref: ReferenceModel) -> list[Violation]:
    out: list[Violation] = []
    for name, got, want in (("search", obs.search, ref.client.search), ("filter", obs.filter, ref.client.filter)):
        if got == want:
            continue
        if action == "CLOSE_DIALOG":
            out.append(Violation(f"keyboard.escape-preserves-view.{name}", f"Closing the dialog changed the {name}",
                                 repr(want), repr(got)))
        else:
            out.append(Violation(f"client.view-state.{name}", f"Board {name} differs from the one selected",
                                 repr(want), repr(got)))
    return out


def _localise(action: str, params: dict[str, Any], ref: ReferenceModel, obs: PublicUIState,
              exp_cards: list[dict[str, Any]], obs_cards: list[dict[str, Any]],
              exp_counts: tuple[int, ...], probe: TrustedProbe,
              pre_snapshot: dict[str, Any] | None,
              prev_cards: list[dict[str, Any]] | None = None) -> list[Violation]:
    out: list[Violation] = []
    base_rows, base_counts = probe.list_tasks("", "")

    # read coherence: the board query serves what is stored (compared with the trusted snapshot).
    # A stale read explains everything else observed on this step.
    stored, served = _by_id(_stored_live_rows(probe.snapshot())), _by_id(base_rows)
    stale = sorted(i for i in set(stored) | set(served)
                   if i not in stored or i not in served or any(stored[i][f] != served[i][f] for f in FIELDS))
    if stale:
        return [Violation("query.stale-read", "Board query serves data that differs from what is stored",
                          "query rows equal stored rows", f"TF-{stale} differ", stale)]

    # counts: internal consistency of the badges with the server's own task list
    if obs.counts != exp_counts:
        own = {s: 0 for s in STATUSES}
        for r in base_rows:
            own[r["status"]] += 1
        if any(base_counts.get(s, 0) != own[s] for s in STATUSES):
            out.append(Violation("aggregate.column-count", "Column count badge disagrees with the column's tasks",
                                 str(own), str(base_counts)))
        elif obs.search.strip() or obs.filter:
            # badges are project-wide: the active query must not change them
            _, scoped = probe.list_tasks(obs.search, obs.filter or "")
            if any(scoped.get(s, 0) != base_counts.get(s, 0) for s in STATUSES):
                out.append(Violation("aggregate.count-scope.query", "Column badges change with the active query",
                                     str(base_counts), str(scoped)))

    if exp_cards == obs_cards and obs.modal == ref.client.modal:
        return out

    ref_rows = ref.server.query("", "")
    act, exp = _by_id(base_rows), _by_id(ref_rows)
    missing = sorted(set(exp) - set(act))
    extra = sorted(set(act) - set(exp))
    diffs = [(i, f) for i in sorted(set(exp) & set(act)) for f in FIELDS if exp[i][f] != act[i][f]]

    if missing or extra or diffs:
        prov = ref.server.prov
        # undo is LIFO: a task the reference restored is absent while a deletion that is still on the
        # stack came back instead (possibly observed only later, once both are visible)
        undone = [i for i in missing if ref.server.last_write.get(i) == "undo"]
        wrong = [i for i in extra if i in ref.server.undo
                 and not (action == "DELETE_TASK_WITH_CONFIRM" and i == params.get("task_id"))]
        if undone and wrong:
            out.append(Violation("undo.stack-order.exists", "Undo restored an older deletion, not the latest",
                                 f"TF-{undone} restored", f"TF-{wrong} restored instead", [*undone, *wrong]))
            missing = [i for i in missing if i not in undone]
            extra = [i for i in extra if i not in wrong]
        elif wrong and ref.server.last_undo_id is not None:
            # the latest deletion came back as it should, but deletions still on the stack came back too
            out.append(Violation("undo.over-restore.exists", "Undo also restored earlier deletions",
                                 f"only TF-{ref.server.last_undo_id} restored", f"TF-{wrong} restored too", wrong))
            extra = [i for i in extra if i not in wrong]
        if action == "DUPLICATE_TASK":
            # one Duplicate creates exactly one new task; ids newer than every task the contract knows
            # appeared during this action
            known = max(ref.server.tasks) if ref.server.tasks else 0
            copies = [i for i in extra if i > known]
            if copies:
                out.append(Violation("duplicate.copy-count", "Duplicate created more than one copy",
                                     "one new task", f"TF-{copies} created as well", copies))
                extra = [i for i in extra if i not in copies]
        # existence discrepancies are named after the workflow that last decided existence
        kept = [i for i in extra if prov.get((i, "exists")) == "delete" and not missing
                and action == "DELETE_TASK_WITH_CONFIRM" and i == params.get("task_id")]
        if kept:
            # the confirmed task is still there and nothing else was removed in its place
            out.append(Violation("delete.not-removed", "Confirmed delete left the task in place",
                                 f"TF-{kept} removed", f"TF-{kept} still present", kept))
            extra = [i for i in extra if i not in kept]
        wrong_target = [i for i in extra if prov.get((i, "exists")) == "delete"]
        if wrong_target:
            out.append(Violation("delete.wrong-target", "Delete removed a different task than confirmed",
                                 f"TF-{wrong_target} removed", f"TF-{wrong_target} still present; removed {missing}",
                                 [*wrong_target, *missing]))
            missing, extra = [], [i for i in extra if i not in wrong_target]
        restored_now = ref.server.last_undo_id if action == "UNDO_LAST_DELETE" else None
        not_restored = [i for i in missing if i == restored_now]
        missing = [i for i in missing if i != restored_now]
        if missing and ref.server.deletes_since_sync:
            out.append(Violation("delete.collateral-removal", "Delete also removed other tasks",
                                 "only the confirmed task removed", f"also removed {missing}", missing))
            missing = []
        for i in not_restored:
            out.append(Violation("undo.restore-fidelity.exists", "Undo did not restore the task", f"TF-{i} present",
                                 f"TF-{i} absent", [i]))
        for i in missing:
            out.append(Violation("persistence.task-missing", "A live task disappeared", f"TF-{i} present",
                                 f"TF-{i} absent", [i]))
        for i in extra:
            out.append(Violation("persistence.unexpected-task", "An unexpected task appeared", f"TF-{i} absent",
                                 f"TF-{i} present", [i]))
        edited = EDIT_FIELD.get(action)
        pre = {int(r["id"]): r for r in (pre_snapshot or {}).get("tasks", [])}
        if action == "BULK_UPDATE_TWO_TASKS" and pre:
            # rows outside the selection that were consistent just before this bulk update and changed during it
            chosen = {int(x) for x in params.get("ids", [])}
            hit = sorted({i for i, f in diffs if i not in chosen and i in pre
                          and all(pre[i][g] == exp[i][g] for g in FIELDS)})
            if hit:
                out.append(Violation("bulk.unselected-target", "Bulk update changed tasks that were not selected",
                                     f"only TF-{sorted(chosen)} updated", f"TF-{hit} updated too", hit))
                diffs = [(i, f) for i, f in diffs if i not in hit]
        if action == "BULK_UPDATE_TWO_TASKS":
            # every selected task changed status, but none of them to the status that was chosen
            picked = [int(x) for x in params.get("ids", [])]
            off = sorted(i for i, f in diffs if f == "status" and i in picked)
            if off and not any(act[i]["status"] == params.get("status") for i in picked if i in act):
                out.append(Violation("bulk.status-value", "Bulk update applied a different status than the one chosen",
                                     f"status={params.get('status')}", f"status={act[off[0]]['status']}", off))
                diffs = [(i, f) for i, f in diffs if not (f == "status" and i in off)]
        for i, f in diffs:
            # A side effect means *this* edit changed a field that was consistent just before it.
            current_edit = (edited is not None and params.get("task_id") == i and i in pre
                            and pre[i][f] == exp[i][f])
            how = ref.server.prov.get((i, f), "seed")
            if how == "undo" and (i, f) in ref.server.diverged_before_undo:
                # the row was already divergent while deleted: undo restored it faithfully
                how = ref.server.prov_before_undo.get((i, f), "seed")
            src = ref.server.dup_source.get(i)
            if how == "duplicate" and src in act and act[src][f] == act[i][f]:
                # faithful copy of a source whose own value had already diverged: blame the source
                how = ref.server.prov.get((src, f), "seed")
            fp = field_fingerprint(f, how, current_edit, edited)
            if f != "status" and ref.server.last_write.get(i) == "bulk":
                # the row's latest accepted write was a bulk status change, which must not touch other fields
                fp = f"bulk.side-effect.{f}"
            out.append(Violation(fp, f"TF-{i} {f} differs from the accepted write", repr(exp[i][f]),
                                 repr(act[i][f]), [i]))
        return _dedupe(out)

    # data is right; check ordering, then the query components one at a time
    if [r["id"] for r in base_rows] != [r["id"] for r in ref_rows]:
        if [RANK[r["priority"]] for r in base_rows] == [RANK[r["priority"]] for r in ref_rows]:
            # priority bands are right; tasks inside a band are not in id order
            out.append(Violation("sort.tie-break", "Tasks of equal priority are not ordered by id",
                                 str([r["id"] for r in ref_rows]), str([r["id"] for r in base_rows])))
        else:
            out.append(Violation("sort.priority-order", "Tasks are not ordered by priority",
                                 str([r["id"] for r in ref_rows]), str([r["id"] for r in base_rows])))
        return out
    q = obs.search
    if q.strip():
        rows_q, _ = probe.list_tasks(q, "")
        if [r["id"] for r in rows_q] != [r["id"] for r in ref.server.query(q, "")]:
            stripped_ok = [r["id"] for r in probe.list_tasks(q.strip(), "")[0]] == [r["id"] for r in ref.server.query(q, "")]
            inner_ok = None if stripped_ok else _inner_match_ok(q, ref, probe)
            out.append(Violation(search_fingerprint(q, stripped_ok, inner_ok), f"Search for {q!r} returned the wrong tasks",
                                 str([r["id"] for r in ref.server.query(q, "")]), str([r["id"] for r in rows_q])))
            return out
    flt = obs.filter
    if flt:
        rows_f, _ = probe.list_tasks("", flt)
        got_f, want_f = [r["id"] for r in rows_f], [r["id"] for r in ref.server.query("", flt)]
        if got_f != want_f:
            if sorted(got_f) == sorted(want_f):
                out.append(Violation("sort.filtered-order", f"Filter {flt} shows the right tasks in the wrong order",
                                     str(want_f), str(got_f)))
            else:
                out.append(Violation(f"filter.status-membership.{flt}", f"Filter {flt} shows the wrong tasks",
                                     str(want_f), str(got_f)))
            return out
    if q.strip() and flt:
        rows_qf, _ = probe.list_tasks(q, flt)
        if [r["id"] for r in rows_qf] != [r["id"] for r in ref.server.query(q, flt)]:
            out.append(Violation("search.filter-composition", "Search + filter combination is wrong", "", ""))
            return out
    # refresh: with the server right, a board that should have been reloaded (every action except the
    # optimistic single-task edits) still shows exactly the cards it showed before this action
    if prev_cards is not None and action not in EDIT_FIELD and _by_id(prev_cards) == _by_id(obs_cards) \
            and _by_id(exp_cards) != _by_id(obs_cards):
        stale = sorted(set(_by_id(exp_cards)) ^ set(_by_id(obs_cards)))
        out.append(Violation("client.view-not-refreshed", "Board was not reloaded after the action",
                             "board reloaded from the server", f"previous board still shown (TF-{stale})", stale))
        return out
    # scope: with the server right, every card shown must satisfy the search/filter the board shows
    # (cards the contract itself keeps on screen, e.g. an edited card that moved column, are exempt)
    exp_ids = {c["id"] for c in exp_cards}
    needle = q.strip().lower()
    off = sorted(c["id"] for c in obs_cards if c["id"] not in exp_ids
                 and ((needle and needle not in c["title"].lower()) or (flt and flt != "ALL" and c["status"] != flt)))
    if off:
        out.append(Violation("client.view-scope", "Board shows tasks outside the active search/filter",
                             f"only tasks matching search={q!r} filter={flt!r}", f"TF-{off} shown", off))
        return out
    if not out:
        out.append(Violation("client.view-consistency", "Board differs from server data with no server fault",
                             str([c["id"] for c in exp_cards]), str([c["id"] for c in obs_cards])))
    return out


def _inner_match_ok(q: str, ref: ReferenceModel, probe: TrustedProbe) -> bool | None:
    """Probe with the query exactly as it is written inside an expected title where it does *not* start
    the title. None if no such title exists; otherwise whether that title is returned."""
    needle = q.strip().lower()
    for t in ref.server.query(q, ""):
        k = t["title"].lower().find(needle)
        if k > 0:
            exact = t["title"][k:k + len(needle)]
            return t["id"] in {r["id"] for r in probe.list_tasks(exact, "")[0]}
    return None


def _dedupe(vs: list[Violation]) -> list[Violation]:
    seen: dict[str, Violation] = {}
    for v in vs:
        if v.fingerprint in seen:
            seen[v.fingerprint].task_ids += v.task_ids
        else:
            seen[v.fingerprint] = v
    return list(seen.values())


ProbeFactory = Callable[[], TrustedProbe]
