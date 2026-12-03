"""SQLite persistence. One fresh database per episode (file-backed for the HTTP app,
``:memory:`` for the fast adapter). Both go through the same code."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable

from .models import Activity, Project, Task

SCHEMA = """
CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE tasks (
  id INTEGER PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  priority TEXT NOT NULL,
  assignee TEXT NOT NULL DEFAULT '',
  due_date TEXT,
  tags TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT
);
CREATE TABLE activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_id INTEGER NOT NULL,
  action TEXT NOT NULL,
  actor TEXT NOT NULL,
  before_json TEXT NOT NULL,
  after_json TEXT NOT NULL,
  at TEXT NOT NULL
);
CREATE TABLE undo_stack (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  task_ids TEXT NOT NULL
);
"""


def _row_to_task(row: sqlite3.Row) -> Task:
    return Task(
        id=row["id"],
        project_id=row["project_id"],
        title=row["title"],
        description=row["description"],
        status=row["status"],
        priority=row["priority"],
        assignee=row["assignee"],
        due_date=row["due_date"],
        tags=json.loads(row["tags"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        deleted_at=row["deleted_at"],
    )


class Repository:
    def __init__(self, path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # projects -----------------------------------------------------------
    def add_project(self, p: Project) -> None:
        self.conn.execute("INSERT INTO projects(id, name) VALUES (?, ?)", (p.id, p.name))

    def projects(self) -> list[Project]:
        rows = self.conn.execute("SELECT id, name FROM projects ORDER BY rowid").fetchall()
        return [Project(r["id"], r["name"]) for r in rows]

    # tasks --------------------------------------------------------------
    def insert_task(self, t: Task) -> None:
        self.conn.execute(
            "INSERT INTO tasks(id, project_id, title, description, status, priority, assignee,"
            " due_date, tags, created_at, updated_at, deleted_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                t.id, t.project_id, t.title, t.description, t.status, t.priority, t.assignee,
                t.due_date, json.dumps(t.tags, ensure_ascii=False), t.created_at, t.updated_at,
                t.deleted_at,
            ),
        )

    def update_task(self, t: Task) -> None:
        self.conn.execute(
            "UPDATE tasks SET title=?, description=?, status=?, priority=?, assignee=?, due_date=?,"
            " tags=?, updated_at=?, deleted_at=? WHERE id=?",
            (
                t.title, t.description, t.status, t.priority, t.assignee, t.due_date,
                json.dumps(t.tags, ensure_ascii=False), t.updated_at, t.deleted_at, t.id,
            ),
        )

    def get_task(self, task_id: int, include_deleted: bool = False) -> Task | None:
        row = self.conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        t = _row_to_task(row)
        if t.deleted_at is not None and not include_deleted:
            return None
        return t

    def all_tasks(self, project_id: str | None = None, include_deleted: bool = False) -> list[Task]:
        q = "SELECT * FROM tasks"
        args: list[object] = []
        clauses = []
        if project_id is not None:
            clauses.append("project_id=?")
            args.append(project_id)
        if not include_deleted:
            clauses.append("deleted_at IS NULL")
        if clauses:
            q += " WHERE " + " AND ".join(clauses)
        q += " ORDER BY id"
        return [_row_to_task(r) for r in self.conn.execute(q, args).fetchall()]

    def next_task_id(self) -> int:
        row = self.conn.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM tasks").fetchone()
        return int(row["n"])

    # activity -----------------------------------------------------------
    def log(self, task_id: int, action: str, before: object, after: object, at: str) -> None:
        self.conn.execute(
            "INSERT INTO activity(task_id, action, actor, before_json, after_json, at)"
            " VALUES (?,?,?,?,?,?)",
            (task_id, action, "tester", json.dumps(before, ensure_ascii=False),
             json.dumps(after, ensure_ascii=False), at),
        )

    def activity(self, limit: int = 20) -> list[Activity]:
        rows = self.conn.execute(
            "SELECT * FROM activity ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            Activity(r["id"], r["task_id"], r["action"], r["actor"], r["before_json"],
                     r["after_json"], r["at"])
            for r in rows
        ]

    def history(self, task_id: int) -> list[Activity]:
        """Audit trail of one task, oldest first."""
        rows = self.conn.execute("SELECT * FROM activity WHERE task_id=? ORDER BY id", (task_id,)).fetchall()
        return [Activity(r["id"], r["task_id"], r["action"], r["actor"], r["before_json"], r["after_json"], r["at"])
                for r in rows]

    # undo ---------------------------------------------------------------
    def push_undo(self, task_ids: Iterable[int]) -> None:
        self.conn.execute("INSERT INTO undo_stack(task_ids) VALUES (?)", (json.dumps(list(task_ids)),))

    def undo_ids(self) -> list[int]:
        rows = self.conn.execute("SELECT task_ids FROM undo_stack ORDER BY seq").fetchall()
        return [int(json.loads(r["task_ids"])[0]) for r in rows]

    def pop_undo(self, oldest_first: bool = False) -> list[int] | None:
        order = "ASC" if oldest_first else "DESC"
        row = self.conn.execute(f"SELECT seq, task_ids FROM undo_stack ORDER BY seq {order} LIMIT 1").fetchone()
        if row is None:
            return None
        self.conn.execute("DELETE FROM undo_stack WHERE seq=?", (row["seq"],))
        return list(json.loads(row["task_ids"]))
