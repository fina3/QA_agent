"""Process-local app state, swapped atomically on every trusted reset."""

from __future__ import annotations

import tempfile
import threading
from pathlib import Path

from .domain_rules import TaskService, TestClock
from .repositories import Repository
from .seed import seed_database


class AppState:
    def __init__(self, db_dir: str | None = None) -> None:
        self.lock = threading.RLock()
        self.db_dir = Path(db_dir or tempfile.mkdtemp(prefix="taskflow-"))
        self.db_dir.mkdir(parents=True, exist_ok=True)
        self.frontend_knobs: frozenset[str] = frozenset()
        self._generation = 0
        self.service = self._fresh("default", 0, frozenset())

    def _fresh(self, scenario_id: str, seed: int, backend_knobs: frozenset[str]) -> TaskService:
        self._generation += 1
        path = self.db_dir / f"episode-{self._generation}.sqlite"
        if path.exists():
            path.unlink()
        repo = Repository(str(path))
        seed_database(repo, scenario_id, seed)
        return TaskService(repo, TestClock(), backend_knobs)

    def reset(self, scenario_id: str, seed: int, backend_knobs: frozenset[str],
              frontend_knobs: frozenset[str]) -> int:
        with self.lock:
            old = self.service
            self.service = self._fresh(scenario_id, seed, backend_knobs)
            self.frontend_knobs = frontend_knobs
            old.repo.close()
            return self._generation
