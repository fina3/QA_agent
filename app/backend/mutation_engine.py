"""Trusted mutation engine: turns bug-template IDs into behaviour knobs.

Only the trusted controller (test harness / worker controller) and the evaluator import this
module. ``tests/unit/test_boundaries.py`` asserts that ``bugscout.rl`` and the policies never
import it.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

CATALOG_PATH = Path(__file__).resolve().parents[2] / "configs" / "bug_catalog.yaml"
FRONTEND_KNOBS = frozenset({"card_title_nowrap", "toast_success_on_reject", "escape_ignored",
                            "board_keeps_filter", "escape_clears_search",
                            "edit_form_sticky_priority", "escape_keeps_toast",
                            "create_refetch_unscoped", "undo_button_stays_enabled", "bulk_selection_sticky",
                            "bulk_status_captured_on_select", "undo_skips_refetch", "duplicate_retries_created",
                            "create_tags_drop_last"})


class UnknownMutation(Exception):
    pass


@dataclass(frozen=True)
class MutationSet:
    backend_knobs: frozenset[str]
    frontend_knobs: frozenset[str]

    @property
    def all_knobs(self) -> frozenset[str]:
        return self.backend_knobs | self.frontend_knobs


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, dict[str, Any]]:
    data = yaml.safe_load(path.read_text())
    bugs: dict[str, dict[str, Any]] = data["bugs"]
    return bugs


def catalog_version(path: Path = CATALOG_PATH) -> str:
    return str(yaml.safe_load(path.read_text())["version"])


def resolve(bug_ids: list[str] | tuple[str, ...], catalog: dict[str, dict[str, Any]] | None = None) -> MutationSet:
    """Fail closed on any unrecognised bug id."""
    cat = catalog or load_catalog()
    be: set[str] = set()
    fe: set[str] = set()
    for b in bug_ids:
        if b not in cat:
            raise UnknownMutation(b)
        knob = cat[b]["knob"]
        (fe if knob in FRONTEND_KNOBS else be).add(knob)
    return MutationSet(frozenset(be), frozenset(fe))
