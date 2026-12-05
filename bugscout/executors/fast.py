"""Fast CPU adapter: TaskFlow's real backend domain code in-process + a Python port of the
React client's state logic (app/frontend/src/App.tsx). No browser, no HTTP.

Fidelity notes (see docs/DESIGN_DECISIONS.md and tests/parity):
  * backend behaviour is *the same code* as the HTTP app (``app.backend.domain_rules``);
  * client behaviour is a hand port; parity tests diff it against the real browser;
  * pure-rendering behaviour (CSS overflow, keyboard focus/Escape) is not modelled, so defects
    that only manifest there can only be found by the browser adapter.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from app.backend.domain_rules import TaskService, TestClock
from app.backend.models import DEFAULT_PROJECT, NotFound, ValidationError
from app.backend.repositories import Repository
from app.backend.seed import seed_database
from bugscout.executors.base import STATUSES, CardView, PublicUIState, StepOutcome
from bugscout.rl.actions import A


class InProcessApp:
    """Stands in for the TaskFlow server process. Owned by the trusted controller."""

    def __init__(self) -> None:
        self.service: TaskService | None = None
        self.ui_config = {"wrapTitles": True, "toastFromResponse": True, "escCloses": True,
                          "boardResetsFilter": True, "escKeepsSearch": True, "freshEditPriority": True,
                          "escDismissesToast": True, "createKeepsView": True, "undoDisables": True,
                          "bulkClearsSelection": True, "bulkUsesCurrentStatus": True, "undoRefetches": True,
                          "dupSingleRequest": True, "createKeepsLastTag": True}

    def reset(self, scenario_id: str, seed: int, backend_knobs: frozenset[str], frontend_knobs: frozenset[str]) -> None:
        if self.service is not None:
            self.service.repo.close()
        repo = Repository(":memory:")
        seed_database(repo, scenario_id, seed)
        self.service = TaskService(repo, TestClock(), backend_knobs)
        self.ui_config = {
            "wrapTitles": "card_title_nowrap" not in frontend_knobs,
            "toastFromResponse": "toast_success_on_reject" not in frontend_knobs,
            "escCloses": "escape_ignored" not in frontend_knobs,
            "boardResetsFilter": "board_keeps_filter" not in frontend_knobs,
            "escKeepsSearch": "escape_clears_search" not in frontend_knobs,  # keyboard: not modelled
            "freshEditPriority": "edit_form_sticky_priority" not in frontend_knobs,
            "escDismissesToast": "escape_keeps_toast" not in frontend_knobs,  # keyboard: not modelled
            "createKeepsView": "create_refetch_unscoped" not in frontend_knobs,
            "undoDisables": "undo_button_stays_enabled" not in frontend_knobs,
            "bulkClearsSelection": "bulk_selection_sticky" not in frontend_knobs,
            "bulkUsesCurrentStatus": "bulk_status_captured_on_select" not in frontend_knobs,
            "undoRefetches": "undo_skips_refetch" not in frontend_knobs,
            "dupSingleRequest": "duplicate_retries_created" not in frontend_knobs,
            "createKeepsLastTag": "create_tags_drop_last" not in frontend_knobs,
        }

    # ---- HTTP-shaped API used by the client model (mirrors app/backend/routes.py) ----
    def svc(self) -> TaskService:
        assert self.service is not None, "app not reset"
        return self.service

    def call(self, fn: Any, *args: Any) -> tuple[int, Any]:
        try:
            return 200, fn(*args)
        except ValidationError as e:
            return 422, {"field": e.field, "message": e.message}
        except NotFound:
            return 404, {"field": "id", "message": "Not found"}

    def query(self, q: str, status: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
        tasks, counts = self.svc().board(DEFAULT_PROJECT, q=q, status=status)
        return [t.public() for t in tasks], counts

    # ---- trusted probe interface (oracle only) ----
    def list_tasks(self, q: str, status: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
        return self.query(q, status)

    def snapshot(self) -> dict[str, Any]:
        repo = self.svc().repo
        return {"tasks": [dict(t.public(), deleted=t.deleted_at is not None)
                          for t in repo.all_tasks(include_deleted=True)],
                "undo": repo.undo_ids()}


@dataclass
class ClientState:
    tasks: list[dict[str, Any]] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    search: str = ""
    filter: str | None = None
    modal: str | None = None
    modal_task_id: int | None = None
    modal_error: bool = False
    toast_kind: str | None = None
    can_undo: bool = False
    original: dict[str, Any] = field(default_factory=dict)   # edit dialog: values at open time
    draft: dict[str, Any] = field(default_factory=dict)      # edit dialog: fields the user changed
    last_priority: str | None = None                         # last priority saved from the edit dialog
    last_bulk: list[int] = field(default_factory=list)       # ids sent with the last bulk update
    bulk_status: str = "DONE"                                # value of the bulk status dropdown


def _parse_tags(tags: list[str], keep_last: bool = True) -> list[str]:
    # the UI round-trips tags through a comma separated text input
    parts = ", ".join(tags).split(",")
    if not keep_last:
        parts = parts[:-1]
    return [t.strip() for t in parts if t.strip()]


class FastActionExecutor:
    kind = "fast"

    def __init__(self, app: InProcessApp) -> None:
        self.app = app
        self.c = ClientState()

    # ------------------------------------------------------------------ client logic
    def _fetch(self, scoped: bool = True) -> None:
        tasks, counts = self.app.query(self.c.search if scoped else "", (self.c.filter or "") if scoped else "")
        self.c.tasks = tasks
        self.c.counts = counts

    def _page_load(self) -> None:
        self.c = ClientState()
        self._fetch()

    def _rejected_toast(self) -> str:
        return "error" if self.app.ui_config["toastFromResponse"] else "success"

    def start_episode(self) -> PublicUIState:
        self._page_load()
        return self.observe()

    def observe(self) -> PublicUIState:
        cards: list[CardView] = []
        for st in STATUSES:
            for t in self.c.tasks:
                if t["status"] == st:
                    cards.append(CardView(t["id"], st, t["title"], t["priority"], t["assignee"],
                                          t["due_date"], tuple(t["tags"])))
        counts = tuple(self.c.counts.get(s, 0) for s in STATUSES)
        return PublicUIState(
            cards=tuple(cards), counts=(counts[0], counts[1], counts[2], counts[3]),
            modal=self.c.modal, modal_task_id=self.c.modal_task_id, modal_error=self.c.modal_error,
            search=self.c.search, filter=self.c.filter, toast_kind=self.c.toast_kind,
            can_undo=self.c.can_undo,
        )

    def _task(self, task_id: int | None) -> dict[str, Any] | None:
        for t in self.c.tasks:
            if t["id"] == task_id:
                return t
        return None

    def _submit_create(self, p: dict[str, Any]) -> None:
        payload = {"title": p["title"], "description": p.get("description", ""), "assignee": p.get("assignee", "").strip(),
                   "due_date": p.get("due_date") or None,
                   "tags": _parse_tags(p.get("tags", []), self.app.ui_config["createKeepsLastTag"]),
                   "priority": "MEDIUM", "status": "BACKLOG"}
        self.c.modal, self.c.modal_task_id, self.c.modal_error = "create", None, False
        code, _ = self.app.call(self.app.svc().create, DEFAULT_PROJECT, payload)
        if code == 200:
            self.c.modal = None
            self.c.toast_kind = "success"
            self._fetch(scoped=self.app.ui_config["createKeepsView"])
        else:
            self.c.modal_error = True
            self.c.toast_kind = self._rejected_toast()

    def _open_edit(self, task_id: int) -> None:
        cur = self._task(task_id)
        assert cur is not None
        self.c.modal, self.c.modal_task_id, self.c.modal_error = "edit", task_id, False
        self.c.original, self.c.draft = dict(cur), {}
        if not self.app.ui_config["freshEditPriority"] and self.c.last_priority is not None:
            self.c.draft["priority"] = self.c.last_priority

    def _submit_edit(self, task_id: int, change: dict[str, Any]) -> None:
        cur = self._task(task_id)
        assert cur is not None
        # the dialog keeps earlier (rejected) input; Save sends every field that differs from open time
        self.c.draft.update(change)
        changed = {k: v for k, v in self.c.draft.items() if self.c.original.get(k) != v}
        code, body = self.app.call(self.app.svc().update, task_id, changed)
        if code == 200:
            if "priority" in changed:
                self.c.last_priority = changed["priority"]
            updated = body.public()
            if cur["status"] == updated["status"]:
                self.c.tasks = [updated if t["id"] == task_id else t for t in self.c.tasks]
            else:  # moved cards go to the bottom of their new column (see App.tsx)
                self.c.tasks = [t for t in self.c.tasks if t["id"] != task_id] + [updated]
            self.c.modal, self.c.modal_task_id, self.c.modal_error = None, None, False
            self.c.toast_kind = "success"
        else:
            self.c.modal_error = True
            self.c.toast_kind = self._rejected_toast()

    def execute(self, action: int, params: dict[str, Any]) -> StepOutcome:
        t0 = time.perf_counter()
        a = A(action)
        c = self.c
        out = StepOutcome(valid=True, params=params)
        c.toast_kind = None  # every UI action starts with a click/keypress that dismisses the toast
        svc = self.app.svc()
        if a == A.OPEN_BOARD:
            c.modal, c.modal_task_id, c.modal_error = None, None, False
            c.search = ""
            if self.app.ui_config["boardResetsFilter"]:
                c.filter = None
            self._fetch()
        elif a in (A.OPEN_TASK_FROM_VISIBLE_LIST, A.OPEN_NEXT_VISIBLE_TASK):
            self._open_edit(params["task_id"])
        elif a == A.CLOSE_DIALOG:
            c.modal, c.modal_task_id, c.modal_error = None, None, False
            out.escape_left_open = None  # keyboard handling is not modelled in the fast adapter
        elif a in (A.CREATE_TASK_VALID, A.CREATE_TASK_EMPTY_TITLE, A.CREATE_TASK_LONG_TITLE):
            self._submit_create(params)
        elif a == A.EDIT_TASK_TITLE:
            self._submit_edit(params["task_id"], {"title": params["title"]})
        elif a == A.SET_TASK_STATUS_NEXT:
            self._submit_edit(params["task_id"], {"status": params["status"]})
        elif a == A.SET_TASK_PRIORITY_HIGH:
            self._submit_edit(params["task_id"], {"priority": "HIGH"})
        elif a == A.DUPLICATE_TASK:
            code, _ = self.app.call(svc.duplicate, params["task_id"])
            if code == 200 and not self.app.ui_config["dupSingleRequest"]:
                self.app.call(svc.duplicate, params["task_id"])  # the client retries a 201 as if it had failed
            c.modal, c.modal_task_id, c.modal_error = None, None, False
            c.toast_kind = "success"
            self._fetch()
        elif a == A.DELETE_TASK_WITH_CONFIRM:
            self.app.call(svc.delete, params["task_id"])
            c.modal, c.modal_task_id, c.modal_error = None, None, False
            c.can_undo = True
            c.toast_kind = "success"
            self._fetch()
        elif a == A.UNDO_LAST_DELETE:
            code, _ = self.app.call(svc.undo)
            c.can_undo = code == 200 and not self.app.ui_config["undoDisables"]
            c.toast_kind = "success" if code == 200 else "error"
            if code != 200 or self.app.ui_config["undoRefetches"]:
                self._fetch()
        elif a in (A.SEARCH_CASE_VARIANT, A.SEARCH_WITH_WHITESPACE):
            c.search = params["q"]
            self._fetch()
        elif a == A.APPLY_STATUS_FILTER:
            c.filter = params["filter"]
            self._fetch()
        elif a == A.BULK_UPDATE_TWO_TASKS:
            ids = list(params["ids"])
            if not self.app.ui_config["bulkClearsSelection"]:
                visible = {t["id"] for t in c.tasks}
                ids += [i for i in c.last_bulk if i in visible and i not in ids]
            # the dropdown value when the bulk bar opened (first tick) vs. the value picked before Apply
            status = params["status"] if self.app.ui_config["bulkUsesCurrentStatus"] else c.bulk_status
            c.bulk_status = params["status"]
            self.app.call(svc.bulk_status, ids, status)
            c.last_bulk = ids
            c.toast_kind = "success"
            self._fetch()
        elif a == A.RELOAD_AND_INSPECT:
            self._page_load()
            out.csv_text = svc.export_csv(DEFAULT_PROJECT)
        out.elapsed_ms = (time.perf_counter() - t0) * 1000
        return out

    def close(self) -> None:
        pass
