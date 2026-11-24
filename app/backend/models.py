"""TaskFlow canonical data model (shared by the HTTP app and the fast in-process adapter)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

STATUSES: tuple[str, ...] = ("BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE")
PRIORITIES: tuple[str, ...] = ("LOW", "MEDIUM", "HIGH")
PRIORITY_RANK: dict[str, int] = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
FILTER_VALUES: tuple[str, ...] = ("BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE", "ALL")
TITLE_MAX = 200
DEFAULT_PROJECT = "web"


@dataclass
class Project:
    id: str
    name: str


@dataclass
class Task:
    id: int
    project_id: str
    title: str
    description: str
    status: str
    priority: str
    assignee: str
    due_date: str | None
    tags: list[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    deleted_at: str | None = None

    def public(self) -> dict[str, Any]:
        """Fields served by the public API (what the browser can render)."""
        return {
            "id": self.id,
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "assignee": self.assignee,
            "due_date": self.due_date,
            "tags": list(self.tags),
        }


@dataclass
class Activity:
    id: int
    task_id: int
    action: str
    actor: str
    before_json: str
    after_json: str
    at: str


class ValidationError(Exception):
    def __init__(self, field_name: str, message: str) -> None:
        super().__init__(message)
        self.field = field_name
        self.message = message


class NotFound(Exception):
    pass
