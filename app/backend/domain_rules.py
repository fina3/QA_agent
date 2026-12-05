"""TaskFlow business logic.

This is the *product under test*. It contains behaviour switches ("knobs") through which the
trusted mutation engine injects defects. Knob names describe behaviour, not bug IDs, and are
never returned by any public endpoint. With no knobs enabled this module implements the
TaskFlow contract documented in docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import unicodedata
from collections.abc import Iterable

from .models import (
    PRIORITIES,
    PRIORITY_RANK,
    STATUSES,
    TITLE_MAX,
    NotFound,
    Task,
    ValidationError,
)
from .repositories import Repository


class TestClock:
    """Deterministic run-relative UTC clock. Advances one minute per write."""

    __test__ = False  # not a pytest class

    def __init__(self, start: str = "2026-01-05T09:00:00+00:00") -> None:
        self._t = dt.datetime.fromisoformat(start)

    def now(self) -> str:
        self._t += dt.timedelta(minutes=1)
        return self._t.isoformat()


class TaskService:
    def __init__(self, repo: Repository, clock: TestClock, knobs: Iterable[str] = ()) -> None:
        self.repo = repo
        self.clock = clock
        self.knobs = frozenset(knobs)
        # read-through row cache (title/status/priority) filled by board queries
        self._row_cache: dict[int, tuple[str, str, str]] = {}
        # board query cache: (project, q, status) -> (tasks, counts)
        self._board_cache: dict[tuple[str, str, str], tuple[list[Task], dict[str, int]]] = {}

    def _k(self, name: str) -> bool:
        return name in self.knobs

    # ------------------------------------------------------------------ validation
    def _validate_title_create(self, raw: object) -> str:
        if not isinstance(raw, str):
            raise ValidationError("title", "Title is required")
        title = raw if self._k("create_title_untrimmed_check") else raw.strip()
        if len(title) == 0:
            raise ValidationError("title", "Title is required")
        limit = 250 if self._k("create_title_limit_250") else TITLE_MAX
        if len(title) > limit:
            raise ValidationError("title", f"Title must be at most {TITLE_MAX} characters")
        if self._k("create_rejects_markup_chars") and any(ch in title for ch in '"<>'):
            raise ValidationError("title", "Title contains unsupported characters")
        return title

    def _validate_title_edit(self, raw: object) -> str:
        if not isinstance(raw, str):
            raise ValidationError("title", "Title is required")
        title = raw if self._k("edit_title_untrimmed_check") else raw.strip()
        if len(title) == 0:
            raise ValidationError("title", "Title is required")
        # the edit path re-checks against the old column width (VARCHAR(160)) left over from before the migration
        if len(title) > (160 if self._k("edit_title_legacy_limit") else TITLE_MAX):
            raise ValidationError("title", f"Title must be at most {TITLE_MAX} characters")
        if self._k("edit_title_ascii_fold"):
            title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii").strip()
        return title

    @staticmethod
    def _smart_quotes(title: str) -> str:
        """Typographic quotes for display ("a" -> “a”)."""
        out, opening = [], True
        for ch in title:
            if ch == '"':
                out.append("\u201c" if opening else "\u201d")
                opening = not opening
            else:
                out.append(ch)
        return "".join(out)

    @staticmethod
    def _validate_enum(value: object, allowed: tuple[str, ...], name: str) -> str:
        if value not in allowed:
            raise ValidationError(name, f"Invalid {name}")
        return str(value)

    @staticmethod
    def _validate_date(value: object) -> str | None:
        if value in (None, ""):
            return None
        try:
            return dt.date.fromisoformat(str(value)).isoformat()
        except ValueError as exc:
            raise ValidationError("due_date", "Invalid date") from exc

    @staticmethod
    def _clean_tags(value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        out: list[str] = []
        for v in value:
            s = str(v).strip()
            if s and s not in out:
                out.append(s)
        return out

    # ------------------------------------------------------------------ queries
    def _title_match(self, title: str, needle: str) -> bool:
        if self._k("search_title_prefix"):
            return title.startswith(needle)  # LIKE 'q%' (index-friendly)
        return needle in title

    def _sort_key(self, t: Task) -> tuple[int, int]:
        rank = dict(PRIORITY_RANK)
        if self._k("sort_high_after_low"):
            rank = {"MEDIUM": 1, "LOW": 2, "HIGH": 3}
        return (rank[t.priority], t.id)

    def list_tasks(self, project_id: str, q: str = "", status: str = "") -> list[Task]:
        tasks = self.repo.all_tasks(project_id)
        if q:
            needle = q.lstrip() if self._k("search_lstrip_only") else q.strip()
            if needle:
                if self._k("search_case_sensitive"):
                    tasks = [t for t in tasks if self._title_match(t.title, needle)]
                else:
                    n = needle.lower()
                    tasks = [t for t in tasks if self._title_match(t.title.lower(), n)]
        if status and status != "ALL":
            tasks = [t for t in tasks if t.status == status]
        elif status == "ALL" and self._k("all_filter_drops_blocked"):
            tasks = [t for t in tasks if t.status != "BLOCKED"]
        for t in tasks:
            self._row_cache.setdefault(t.id, (t.title, t.status, t.priority))
        if status and status != "ALL" and self._k("status_filter_id_order"):
            return sorted(tasks, key=lambda t: t.id)
        if self._k("sort_recent_first_within_priority"):
            # most recently touched first inside each priority band
            recent = sorted(tasks, key=lambda t: t.updated_at, reverse=True)
            return sorted(recent, key=lambda t: self._sort_key(t)[0])
        return sorted(tasks, key=self._sort_key)

    def board(self, project_id: str, q: str = "", status: str = "") -> tuple[list[Task], dict[str, int]]:
        """One board query: the visible tasks plus the column badges."""
        key = (project_id, q, status)
        cached = self._k("board_cache_skips_edit") and not q and not status  # the default board view
        if cached and key in self._board_cache:
            tasks, counts = self._board_cache[key]
            return list(tasks), dict(counts)
        tasks = self.list_tasks(project_id, q=q, status=status)
        counts = self.column_counts(project_id, q=q)
        if cached:
            self._board_cache[key] = (list(tasks), dict(counts))
        return tasks, counts

    def _invalidate(self) -> None:
        self._board_cache.clear()

    def column_counts(self, project_id: str, q: str = "") -> dict[str, int]:
        if q.strip() and self._k("counts_follow_search"):
            tasks = self.list_tasks(project_id, q=q)
        else:
            tasks = self.repo.all_tasks(project_id, include_deleted=self._k("counts_include_deleted"))
        counts = {s: 0 for s in STATUSES}
        for t in tasks:
            counts[t.status] += 1
        return counts

    def get(self, task_id: int) -> Task:
        t = self.repo.get_task(task_id)
        if t is None:
            raise NotFound(task_id)
        return t

    # ------------------------------------------------------------------ commands
    def create(self, project_id: str, payload: dict[str, object]) -> Task:
        title = self._validate_title_create(payload.get("title"))
        if self._k("create_smart_quotes"):
            title = self._smart_quotes(title)
        priority = self._validate_enum(payload.get("priority", "MEDIUM"), PRIORITIES, "priority")
        status = self._validate_enum(payload.get("status", "BACKLOG"), STATUSES, "status")
        due = self._validate_date(payload.get("due_date"))
        if due is not None and self._k("create_due_date_minus_one"):
            due = (dt.date.fromisoformat(due) - dt.timedelta(days=1)).isoformat()
        now = self.clock.now()
        t = Task(
            id=self.repo.next_task_id(),
            project_id=project_id,
            title=title,
            description=str(payload.get("description") or ""),
            status=status,
            priority=priority,
            assignee=str(payload.get("assignee") or "").strip(),
            due_date=due,
            tags=self._clean_tags(payload.get("tags")),
            created_at=now,
            updated_at=now,
        )
        self.repo.insert_task(t)
        self.repo.log(t.id, "create", None, t.public(), now)
        self._invalidate()
        return t

    def update(self, task_id: int, payload: dict[str, object]) -> Task:
        t = self.get(task_id)
        before = t.public()
        if "title" in payload:
            t.title = self._validate_title_edit(payload["title"])
            if self._k("rename_revalidates_due_date"):
                # a renamed task re-runs the form field checks (fields absent from a partial update read as empty)
                t.due_date = self._validate_date(payload.get("due_date"))
        if "description" in payload:
            t.description = str(payload["description"] or "")
        if "priority" in payload:
            t.priority = self._validate_enum(payload["priority"], PRIORITIES, "priority")
            if t.priority == "HIGH" and self._k("high_priority_resets_status"):
                t.status = "BACKLOG"
        if "assignee" in payload:
            t.assignee = str(payload["assignee"] or "").strip()
        if "due_date" in payload:
            t.due_date = self._validate_date(payload["due_date"])
        if "tags" in payload:
            t.tags = self._clean_tags(payload["tags"])
        response_status = t.status
        if "status" in payload:
            response_status = self._validate_enum(payload["status"], STATUSES, "status")
            if not self._k("status_edit_not_persisted"):
                t.status = response_status
            if response_status == "DONE" and self._k("done_clears_assignee"):
                t.assignee = ""
        t.updated_at = self.clock.now()
        self.repo.update_task(t)
        self.repo.log(t.id, "update", before, t.public(), t.updated_at)
        # The response reflects what the client asked for (this is where a non-persisted
        # write becomes visible only after a reload).
        t.status = response_status
        return t

    def duplicate(self, task_id: int) -> Task:
        src = self.get(task_id)
        title, status, priority = src.title, src.status, src.priority
        if self._k("duplicate_reads_row_cache") and src.id in self._row_cache:
            title, status, priority = self._row_cache[src.id]
        now = self.clock.now()
        t = Task(
            id=self.repo.next_task_id(),
            project_id=src.project_id,
            title=title,
            description=src.description,
            status=status,
            priority=priority,
            assignee="" if self._k("duplicate_drops_assignee") else src.assignee,
            due_date=src.due_date,
            tags=list(src.tags),
            created_at=now,
            updated_at=now,
        )
        self.repo.insert_task(t)
        self.repo.log(t.id, "duplicate", {"source": src.id}, t.public(), now)
        self._invalidate()
        return t

    def delete(self, task_id: int) -> list[int]:
        target = self.get(task_id)
        if self._k("delete_done_routes_to_archive") and target.status == "DONE":
            # completed tasks go through the archive path; the archive flag lives in a table this build never writes
            self.repo.log(target.id, "delete", target.public(), None, self.clock.now())
            return [target.id]
        project_tasks = self.repo.all_tasks(target.project_id)
        victims = [target]
        if self._k("delete_off_by_one"):
            later = [t for t in project_tasks if t.id > target.id]
            earlier = [t for t in project_tasks if t.id < target.id]
            if later:
                victims = [later[0]]
            elif earlier:
                victims = [earlier[-1]]
        if self._k("delete_same_title_collateral"):
            victims += [t for t in project_tasks if t.title == target.title and t.id != target.id]
        now = self.clock.now()
        for v in victims:
            before = v.public()
            v.deleted_at = now
            v.updated_at = now
            self.repo.update_task(v)
            self.repo.log(v.id, "delete", before, None, now)
        self.repo.push_undo([victims[0].id])
        self._invalidate()
        return [v.id for v in victims]

    def undo(self) -> Task:
        ids = self.repo.pop_undo(oldest_first=self._k("undo_pops_oldest"))
        if not ids:
            raise NotFound("undo")
        if self._k("undo_drains_stack"):
            while (more := self.repo.pop_undo()) is not None:
                ids += more
        self._invalidate()
        restored: Task | None = None
        now = self.clock.now()
        for task_id in ids:
            t = self.repo.get_task(task_id, include_deleted=True)
            if t is None:
                continue
            if self._k("undo_restores_first_revision"):
                self._restore_revision(t, first=True)
            t.deleted_at = None
            t.updated_at = now
            if self._k("undo_drops_tags"):
                t.tags = []
            self.repo.update_task(t)
            self.repo.log(t.id, "undo", None, t.public(), now)
            restored = restored or t
        if restored is None:
            raise NotFound("undo")
        return restored

    def _restore_revision(self, t: Task, first: bool) -> None:
        """Rebuild a row from its audit trail (the image recorded before a write, or after a create/copy)."""
        history = self.repo.history(t.id)
        if not history:
            return
        entry = history[0] if first else history[-1]
        before, after = json.loads(entry.before_json), json.loads(entry.after_json)
        image = before if isinstance(before, dict) and "title" in before else after
        if not isinstance(image, dict) or "title" not in image:
            return
        t.title, t.status, t.priority = image["title"], image["status"], image["priority"]
        t.assignee, t.due_date, t.tags = image["assignee"], image["due_date"], list(image["tags"])

    def bulk_status(self, task_ids: list[int], status: str) -> list[Task]:
        status = self._validate_enum(status, STATUSES, "status")
        ids = list(task_ids)
        if self._k("bulk_skips_last") and len(ids) > 1:
            ids = ids[:-1]
        out = []
        now = self.clock.now()
        for task_id in ids:
            t = self.get(task_id)
            before = t.public()
            t.status = status
            if t.priority == "HIGH" and self._k("bulk_coerces_high_priority"):
                t.priority = "MEDIUM"
            t.updated_at = now
            self.repo.update_task(t)
            self.repo.log(t.id, "bulk_status", before, t.public(), now)
            out.append(t)
        self._invalidate()
        return out

    def _export_title(self, title: str) -> str:
        if self._k("export_clips_titles") and len(title) > 100:
            return title[:99] + "\u2026"  # spreadsheet-friendly cell width
        return title

    def _export_priority(self, t: Task) -> str:
        if self._k("export_priority_from_row_cache") and t.id in self._row_cache:
            return self._row_cache[t.id][2]  # avoids a second lookup per row
        return t.priority

    def _export_date(self, due: str | None) -> str:
        if due and self._k("export_locale_dates"):
            return dt.date.fromisoformat(due).strftime("%m/%d/%Y")  # spreadsheet locale (en-US)
        return due or ""

    def export_csv(self, project_id: str) -> str:
        tasks = self.repo.all_tasks(None if self._k("export_ignores_project") else project_id)
        header = ["id", "title", "status", "priority", "assignee", "due_date", "tags"]
        rows = [
            [str(t.id), self._export_title(t.title), t.status, self._export_priority(t), t.assignee,
             self._export_date(t.due_date), ";".join(t.tags)]
            for t in tasks
        ]
        if self._k("csv_unquoted"):
            lines = [",".join(header)] + [",".join(r) for r in rows]
            return "\r\n".join(lines) + "\r\n"
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        w.writerow(header)
        w.writerows(rows)
        return buf.getvalue()
