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
from .reference_model import FIELDS, ReferenceModel, csv_rows_for, parse_csv, title_verdict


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
             pre_snapshot: dict[str, Any] | None = None) -> tuple[list[Violation], bool]:
    """Returns (violations, mismatch_seen). ``ref`` is the reference *after* applying the action."""
    out: list[Violation] = []
    mismatch = False

    # 1. keyboard contract (only the browser adapter can observe this)
    if action == "CLOSE_DIALOG" and outcome.escape_left_open:
        out.append(Violation("keyboard.escape-closes-dialog", "Escape did not close the dialog",
                             "dialog closed after Escape", "dialog still open after Escape"))

    # 2. layout contract (browser only: DOM geometry)
    if outcome.overflow_ids:
        out.append(Violation("layout.card-title-overflow", "Task title overflows its card",
                             "title wraps inside the card", f"overflow on {list(outcome.overflow_ids)}",
                             list(outcome.overflow_ids)))

    # 3. validation contract for writes with a title
    if exp["accepted"] is not None and action in ("CREATE_TASK_VALID", "CREATE_TASK_EMPTY_TITLE",
                                                  "CREATE_TASK_LONG_TITLE", "EDIT_TASK_TITLE"):
        observed_accepted = obs.modal is None
        if observed_accepted != exp["accepted"]:
            verdict = title_verdict(params.get("title", ""))
            kind = "create" if action.startswith("CREATE") else "edit"
            fp = f"validation.title-{verdict}.{kind}"
            out.append(Violation(fp, f"Title ({verdict}) was {'accepted' if observed_accepted else 'rejected'} on {kind}",
                                 "rejected" if not exp["accepted"] else "accepted",
                                 "accepted" if observed_accepted else "rejected"))
            return out, True

    # 4. notification contract
    if obs.toast_kind != exp["toast"]:
        mismatch = True
        out.append(Violation("notify.toast-matches-outcome", "Toast does not match the save outcome",
                             f"toast={exp['toast']}", f"toast={obs.toast_kind}"))

    # 5. export contract
    if outcome.csv_text is not None:
        # internal consistency: the export must round-trip to the server's own live data
        rows = parse_csv(outcome.csv_text)
        actual_rows, _ = probe.list_tasks("", "")
        want = csv_rows_for(actual_rows)
        if rows != want:
            mismatch = True
            out.append(Violation("export.csv-roundtrip", "Exported CSV does not round-trip",
                                 f"{len(want) - 1} rows matching task data",
                                 f"{(len(rows) - 1) if rows else 'unparseable'} rows / field mismatch"))

    # 6. board contract
    exp_cards = ref.expected_cards()
    obs_cards = _cards_as_dicts(obs)
    exp_counts = tuple(ref.client.counts.get(s, 0) for s in STATUSES)
    if exp_cards == obs_cards and exp_counts == obs.counts and obs.modal == ref.client.modal \
            and obs.can_undo == ref.client.can_undo:
        return out, mismatch
    mismatch = True
    out += _localise(action, params, ref, obs, exp_cards, obs_cards, exp_counts, probe, pre_snapshot)
    return out, mismatch


def _localise(action: str, params: dict[str, Any], ref: ReferenceModel, obs: PublicUIState,
              exp_cards: list[dict[str, Any]], obs_cards: list[dict[str, Any]],
              exp_counts: tuple[int, ...], probe: TrustedProbe,
              pre_snapshot: dict[str, Any] | None) -> list[Violation]:
    out: list[Violation] = []
    base_rows, base_counts = probe.list_tasks("", "")

    # counts: internal consistency of the badges with the server's own task list
    if obs.counts != exp_counts:
        own = {s: 0 for s in STATUSES}
        for r in base_rows:
            own[r["status"]] += 1
        if any(base_counts.get(s, 0) != own[s] for s in STATUSES):
            out.append(Violation("aggregate.column-count", "Column count badge disagrees with the column's tasks",
                                 str(own), str(base_counts)))

    if exp_cards == obs_cards and obs.modal == ref.client.modal:
        return out

    ref_rows = ref.server.query("", "")
    act, exp = _by_id(base_rows), _by_id(ref_rows)
    missing = sorted(set(exp) - set(act))
    extra = sorted(set(act) - set(exp))
    diffs = [(i, f) for i in sorted(set(exp) & set(act)) for f in FIELDS if exp[i][f] != act[i][f]]

    if missing or extra or diffs:
        prov = ref.server.prov
        # existence discrepancies are named after the workflow that last decided existence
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
        for i, f in diffs:
            # A side effect means *this* edit changed a field that was consistent just before it.
            current_edit = (edited is not None and params.get("task_id") == i and i in pre
                            and pre[i][f] == exp[i][f])
            how = ref.server.prov.get((i, f), "seed")
            if how == "undo" and i in pre and pre[i][f] != exp[i][f]:
                # the row was already divergent while deleted: undo restored it faithfully
                how = ref.server.prov_before_undo.get((i, f), "seed")
            src = ref.server.dup_source.get(i)
            if how == "duplicate" and src in act and act[src][f] == act[i][f]:
                # faithful copy of a source whose own value had already diverged: blame the source
                how = ref.server.prov.get((src, f), "seed")
            fp = field_fingerprint(f, how, current_edit, edited)
            out.append(Violation(fp, f"TF-{i} {f} differs from the accepted write", repr(exp[i][f]),
                                 repr(act[i][f]), [i]))
        return _dedupe(out)

    # data is right; check ordering, then the query components one at a time
    if [r["id"] for r in base_rows] != [r["id"] for r in ref_rows]:
        out.append(Violation("sort.priority-order", "Tasks are not ordered by priority",
                             str([r["id"] for r in ref_rows]), str([r["id"] for r in base_rows])))
        return out
    q = obs.search
    if q.strip():
        rows_q, _ = probe.list_tasks(q, "")
        if [r["id"] for r in rows_q] != [r["id"] for r in ref.server.query(q, "")]:
            stripped_ok = [r["id"] for r in probe.list_tasks(q.strip(), "")[0]] == [r["id"] for r in ref.server.query(q, "")]
            out.append(Violation(search_fingerprint(q, stripped_ok), f"Search for {q!r} returned the wrong tasks",
                                 str([r["id"] for r in ref.server.query(q, "")]), str([r["id"] for r in rows_q])))
            return out
    flt = obs.filter
    if flt:
        rows_f, _ = probe.list_tasks("", flt)
        if [r["id"] for r in rows_f] != [r["id"] for r in ref.server.query("", flt)]:
            out.append(Violation(f"filter.status-membership.{flt}", f"Filter {flt} shows the wrong tasks",
                                 str([r["id"] for r in ref.server.query('', flt)]), str([r["id"] for r in rows_f])))
            return out
    if q.strip() and flt:
        rows_qf, _ = probe.list_tasks(q, flt)
        if [r["id"] for r in rows_qf] != [r["id"] for r in ref.server.query(q, flt)]:
            out.append(Violation("search.filter-composition", "Search + filter combination is wrong", "", ""))
            return out
    if not out:
        out.append(Violation("client.view-consistency", "Board differs from server data with no server fault",
                             str([c["id"] for c in exp_cards]), str([c["id"] for c in obs_cards])))
    return out


def _dedupe(vs: list[Violation]) -> list[Violation]:
    seen: dict[str, Violation] = {}
    for v in vs:
        if v.fingerprint in seen:
            seen[v.fingerprint].task_ids += v.task_ids
        else:
            seen[v.fingerprint] = v
    return list(seen.values())


ProbeFactory = Callable[[], TrustedProbe]
