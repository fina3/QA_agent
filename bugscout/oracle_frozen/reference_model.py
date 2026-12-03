"""Independent reference implementation of the TaskFlow product contract (server + client).

Written from the contract in docs/ARCHITECTURE.md, *not* by importing app code: this module must
not import ``app.*`` (enforced by tests/unit/test_boundaries.py). It also tracks, per task field,
which workflow last wrote it (provenance), which the oracle uses to name violations.
"""

from __future__ import annotations

import copy
import csv
import io
from dataclasses import dataclass, field
from typing import Any

STATUSES = ("BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE")
RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
TITLE_MAX = 200
PROJECT = "web"
FIELDS = ("title", "status", "priority", "assignee", "due_date", "tags")


@dataclass
class RefTask:
    id: int
    project_id: str
    title: str
    status: str
    priority: str
    assignee: str
    due_date: str | None
    tags: list[str]
    deleted: bool = False

    def view(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "status": self.status, "priority": self.priority,
                "assignee": self.assignee, "due_date": self.due_date, "tags": list(self.tags)}


def title_verdict(raw: str) -> str:
    """'ok' | 'blank' | 'length' per the title contract (trimmed, 1..200 chars)."""
    t = raw.strip()
    if not t:
        return "blank"
    if len(t) > TITLE_MAX:
        return "length"
    return "ok"


class RefServer:
    def __init__(self, snapshot: dict[str, Any]) -> None:
        self.tasks: dict[int, RefTask] = {}
        self.prov: dict[tuple[int, str], str] = {}
        self.undo: list[int] = []
        self.dup_source: dict[int, int] = {}
        self.prov_before_undo: dict[tuple[int, str], str] = {}
        self.last_undo_id: int | None = None
        self.last_write: dict[int, str] = {}  # workflow of the latest accepted write to each row
        self.diverged_before_undo: set[tuple[int, str]] = set()  # (id, field) already off while deleted
        self.load(snapshot, provenance="seed")

    def load(self, snapshot: dict[str, Any], provenance: str) -> None:
        new: dict[int, RefTask] = {}
        for r in snapshot["tasks"]:
            t = RefTask(r["id"], r["project_id"], r["title"], r["status"], r["priority"], r["assignee"],
                        r["due_date"], list(r["tags"]), bool(r.get("deleted", False)))
            old = self.tasks.get(t.id)
            if old is None or old.deleted != t.deleted:
                self.prov[(t.id, "exists")] = provenance
            for f in FIELDS:
                key = (t.id, f)
                if old is None:
                    self.prov.setdefault(key, provenance)
                elif getattr(old, f) != getattr(t, f):
                    self.prov[key] = provenance
            new[t.id] = t
        self.tasks = new
        self.undo = [int(x) for x in snapshot.get("undo", [])]
        self.deletes_since_sync = 0

    def _set_prov(self, task_id: int, fields: tuple[str, ...], how: str) -> None:
        for f in fields:
            self.prov[(task_id, f)] = how

    def live(self) -> list[RefTask]:
        return [t for t in self.tasks.values() if t.project_id == PROJECT and not t.deleted]

    def query(self, q: str, status: str) -> list[dict[str, Any]]:
        ts = self.live()
        needle = q.strip().lower()
        if needle:
            ts = [t for t in ts if needle in t.title.lower()]
        if status and status != "ALL":
            ts = [t for t in ts if t.status == status]
        ts.sort(key=lambda t: (RANK[t.priority], t.id))
        return [t.view() for t in ts]

    def counts(self) -> dict[str, int]:
        c = {s: 0 for s in STATUSES}
        for t in self.live():
            c[t.status] += 1
        return c

    def csv_rows(self) -> list[list[str]]:
        return csv_rows_for([t.view() for t in self.live()])

    def _next_id(self) -> int:
        return max(self.tasks) + 1 if self.tasks else 1

    # commands return (accepted, response_view | None)
    def create(self, p: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
        if title_verdict(p["title"]) != "ok":
            return False, None
        tags: list[str] = []
        for x in p.get("tags", []):
            x = str(x).strip()
            if x and x not in tags:
                tags.append(x)
        t = RefTask(self._next_id(), PROJECT, p["title"].strip(), "BACKLOG", "MEDIUM",
                    str(p.get("assignee", "")).strip(), p.get("due_date") or None, tags)
        self.tasks[t.id] = t
        self._set_prov(t.id, (*FIELDS, "exists"), "create")
        self.last_write[t.id] = "create"
        return True, t.view()

    def update(self, task_id: int, changes: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
        t = self.tasks[task_id]
        if "title" in changes and title_verdict(changes["title"]) != "ok":
            return False, None
        for k, v in changes.items():
            setattr(t, k, v.strip() if k == "title" else v)
        self._set_prov(task_id, tuple(changes), "edit")
        self.last_write[task_id] = "edit"
        return True, t.view()

    def duplicate(self, task_id: int) -> None:
        s = self.tasks[task_id]
        t = RefTask(self._next_id(), s.project_id, s.title, s.status, s.priority, s.assignee, s.due_date, list(s.tags))
        self.tasks[t.id] = t
        self._set_prov(t.id, (*FIELDS, "exists"), "duplicate")
        self.dup_source[t.id] = task_id
        self.last_write[t.id] = "duplicate"

    def delete(self, task_id: int) -> None:
        self.tasks[task_id].deleted = True
        self.undo.append(task_id)
        self.prov[(task_id, "exists")] = "delete"
        self.deletes_since_sync += 1
        self.last_write[task_id] = "delete"

    def note_undo_preimage(self, pre_snapshot: dict[str, Any]) -> None:
        """Trusted pre-image of the row the reference just restored: remember which fields had already
        diverged while it was deleted (used only to name a discrepancy seen later)."""
        tid = self.last_undo_id
        if tid is None or tid not in self.tasks:
            return
        row = next((r for r in pre_snapshot.get("tasks", []) if int(r["id"]) == tid), None)
        exp = self.tasks[tid].view()
        for f in FIELDS:
            key = (tid, f)
            if row is not None and row[f] != exp[f]:
                self.diverged_before_undo.add(key)
            else:
                self.diverged_before_undo.discard(key)

    def undo_last(self) -> bool:
        self.last_undo_id = None
        if not self.undo:
            return False
        tid = self.undo.pop()
        self.last_undo_id = tid
        self.tasks[tid].deleted = False
        for f in FIELDS:
            self.prov_before_undo[(tid, f)] = self.prov.get((tid, f), "seed")
        self._set_prov(tid, (*FIELDS, "exists"), "undo")
        self.last_write[tid] = "undo"
        return True

    def bulk(self, ids: list[int], status: str) -> None:
        for i in ids:
            self.tasks[i].status = status
            self._set_prov(i, ("status",), "bulk")
            self.last_write[i] = "bulk"


def _replace_or_move(tasks: list[dict[str, Any]], view: dict[str, Any]) -> list[dict[str, Any]]:
    """Client contract: an edited card stays in place unless its status changed, in which case it
    moves to the bottom of its new column."""
    old = next(t for t in tasks if t["id"] == view["id"])
    if old["status"] == view["status"]:
        return [view if t["id"] == view["id"] else t for t in tasks]
    return [t for t in tasks if t["id"] != view["id"]] + [view]


@dataclass
class RefClient:
    tasks: list[dict[str, Any]] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    search: str = ""
    filter: str | None = None
    modal: str | None = None
    modal_task_id: int | None = None
    modal_error: bool = False
    toast_kind: str | None = None
    can_undo: bool = False
    original: dict[str, Any] = field(default_factory=dict)
    draft: dict[str, Any] = field(default_factory=dict)


def csv_rows_for(tasks: list[dict[str, Any]]) -> list[list[str]]:
    """Export contract: header + one row per live task ordered by id, tags joined by ';'."""
    rows = [["id", "title", "status", "priority", "assignee", "due_date", "tags"]]
    for t in sorted(tasks, key=lambda t: t["id"]):
        rows.append([str(t["id"]), t["title"], t["status"], t["priority"], t["assignee"], t["due_date"] or "",
                     ";".join(t["tags"])])
    return rows


def parse_csv(text: str) -> list[list[str]] | None:
    try:
        return [row for row in csv.reader(io.StringIO(text, newline=""))]
    except csv.Error:
        return None


class ReferenceModel:
    """Expected server + client behaviour. ``apply`` returns the expected outcome."""

    def __init__(self, snapshot: dict[str, Any]) -> None:
        self.server = RefServer(snapshot)
        self.client = RefClient()
        self._fetch()

    def clone(self) -> ReferenceModel:
        return copy.deepcopy(self)

    def _fetch(self) -> None:
        c = self.client
        c.tasks = self.server.query(c.search, c.filter or "")
        c.counts = self.server.counts()

    def expected_cards(self) -> list[dict[str, Any]]:
        out = []
        for st in STATUSES:
            out += [t for t in self.client.tasks if t["status"] == st]
        return out

    def apply(self, action: str, p: dict[str, Any]) -> dict[str, Any]:
        """Apply one semantic action; returns {'accepted': bool|None, 'toast': kind|None}."""
        c, s = self.client, self.server
        c.toast_kind = None
        accepted: bool | None = None
        if action == "OPEN_BOARD":
            c.modal, c.modal_task_id, c.modal_error, c.search, c.filter = None, None, False, "", None
            self._fetch()
        elif action in ("OPEN_TASK_FROM_VISIBLE_LIST", "OPEN_NEXT_VISIBLE_TASK"):
            c.modal, c.modal_task_id, c.modal_error = "edit", p["task_id"], False
            c.original = dict(next(t for t in c.tasks if t["id"] == p["task_id"]))
            c.draft = {}
        elif action == "CLOSE_DIALOG":
            c.modal, c.modal_task_id, c.modal_error = None, None, False
        elif action.startswith("CREATE_TASK"):
            accepted, _ = s.create(p)
            if accepted:
                c.modal, c.modal_task_id, c.modal_error, c.toast_kind = None, None, False, "success"
                self._fetch()
            else:
                c.modal, c.modal_task_id, c.modal_error, c.toast_kind = "create", None, True, "error"
        elif action in ("EDIT_TASK_TITLE", "SET_TASK_STATUS_NEXT", "SET_TASK_PRIORITY_HIGH"):
            key = {"EDIT_TASK_TITLE": "title", "SET_TASK_STATUS_NEXT": "status", "SET_TASK_PRIORITY_HIGH": "priority"}[action]
            tid = p["task_id"]
            c.draft[key] = p[key]
            changes = {k: v for k, v in c.draft.items() if c.original.get(k) != v}
            accepted, view = s.update(tid, changes)
            if accepted:
                assert view is not None
                c.tasks = _replace_or_move(c.tasks, view)
                c.modal, c.modal_task_id, c.modal_error, c.toast_kind = None, None, False, "success"
            else:
                c.modal_error, c.toast_kind = True, "error"
        elif action == "DUPLICATE_TASK":
            s.duplicate(p["task_id"])
            c.modal, c.modal_task_id, c.modal_error, c.toast_kind = None, None, False, "success"
            self._fetch()
        elif action == "DELETE_TASK_WITH_CONFIRM":
            s.delete(p["task_id"])
            c.modal, c.modal_task_id, c.modal_error, c.toast_kind, c.can_undo = None, None, False, "success", True
            self._fetch()
        elif action == "UNDO_LAST_DELETE":
            ok = s.undo_last()
            c.can_undo, c.toast_kind = False, ("success" if ok else "error")
            self._fetch()
        elif action in ("SEARCH_CASE_VARIANT", "SEARCH_WITH_WHITESPACE"):
            c.search = p["q"]
            self._fetch()
        elif action == "APPLY_STATUS_FILTER":
            c.filter = p["filter"]
            self._fetch()
        elif action == "BULK_UPDATE_TWO_TASKS":
            s.bulk(list(p["ids"]), p["status"])
            c.toast_kind = "success"
            self._fetch()
        elif action == "RELOAD_AND_INSPECT":
            self.client = RefClient()
            self._fetch()
        return {"accepted": accepted, "toast": self.client.toast_kind}
