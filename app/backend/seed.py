"""Deterministic synthetic fixtures. Same (scenario_id, seed) -> identical initial state.

All data is synthetic. Seeded titles never contain commas or quotes and seeded priorities are
never HIGH; those states are only reachable through agent actions, which keeps several
defects behind multi-step preconditions instead of being visible at load time.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import random

from .models import DEFAULT_PROJECT, Project, Task
from .repositories import Repository

TITLE_CORPUS = [
    "Audit onboarding emails", "Migrate billing webhooks", "Draft release notes",
    "Review accessibility report", "Fix flaky checkout test", "Update privacy policy page",
    "Café menu copy refresh", "Résumé upload parser", "Design pricing table",
    "Plan Q3 roadmap review", "Optimize hero image sizes", "Set up error budget alerts",
    "Write API pagination docs", "Clean up feature flags", "Interview support team",
    "Localize footer links", "Benchmark search latency", "Archive legacy dashboards",
    "Prototype dark mode", "Rotate staging credentials", "Map customer journey",
    "Naïve Bayes spam review", "Refresh status page", "Consolidate analytics events",
]
ASSIGNEES = ["Ana Ruiz", "Ben Okafor", "Chen Wei", "Dara Novak", "Eli Haddad", "Fay Larsen"]
TAGS = ["frontend", "backend", "design", "docs", "infra", "urgent", "research", "qa"]
PROJECTS = [Project(DEFAULT_PROJECT, "Website Relaunch"), Project("mobile", "Mobile App")]


def _rng(scenario_id: str, seed: int) -> random.Random:
    h = hashlib.sha256(f"{scenario_id}:{seed}".encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def seed_database(repo: Repository, scenario_id: str, seed: int) -> None:
    rng = _rng(scenario_id, seed)
    for p in PROJECTS:
        repo.add_project(p)
    n = rng.randint(8, 12)
    titles = rng.sample(TITLE_CORPUS, n + 3)
    # guarantee every column is populated and at least one LOW exists per column
    statuses = ["BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE"]
    statuses += [rng.choice(statuses) for _ in range(n - 4)]
    rng.shuffle(statuses)
    base = dt.date(2026, 2, 2)
    created = "2026-01-05T08:00:00+00:00"
    tid = 1
    seen_low: set[str] = set()
    for i in range(n):
        status = statuses[i]
        if status not in seen_low:
            priority = "LOW"
            seen_low.add(status)
        else:
            priority = rng.choice(["LOW", "MEDIUM"])
        due = None if rng.random() < 0.2 else (base + dt.timedelta(days=rng.randint(0, 60))).isoformat()
        tags = rng.sample(TAGS, rng.randint(1, 3)) if rng.random() < 0.85 else []
        repo.insert_task(Task(
            id=tid, project_id=DEFAULT_PROJECT, title=titles[i],
            description=f"Synthetic task {tid} for scenario {scenario_id}.",
            status=status, priority=priority, assignee=rng.choice(ASSIGNEES),
            due_date=due, tags=tags, created_at=created, updated_at=created,
        ))
        tid += 1
    for j in range(3):
        repo.insert_task(Task(
            id=tid, project_id="mobile", title=titles[n + j], description="Other project task.",
            status=rng.choice(statuses), priority="MEDIUM", assignee=rng.choice(ASSIGNEES),
            due_date=None, tags=[], created_at=created, updated_at=created,
        ))
        tid += 1
