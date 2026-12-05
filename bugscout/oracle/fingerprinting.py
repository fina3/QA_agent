"""Root-cause fingerprints: ``contract.workflow-or-invariant.field``. Deliberately *not* based on
screenshot hashes or step indexes, so the same root cause seen twice dedupes to one finding."""

from __future__ import annotations

PROVENANCE_PREFIX = {
    "create": "create.field-fidelity",
    "duplicate": "duplicate.field-fidelity",
    "undo": "undo.restore-fidelity",
    "bulk": "bulk.status-update",
    "edit": "edit.persistence",
    "seed": "persistence",
    "resync": "persistence",
}


def field_fingerprint(field: str, provenance: str, current_edit: bool, edited_field: str | None) -> str:
    if current_edit and edited_field is not None and field != edited_field:
        return f"edit.side-effect.{field}"
    return f"{PROVENANCE_PREFIX.get(provenance, 'persistence')}.{field}"


def search_fingerprint(q: str, stripped_query_correct: bool, inner_match_correct: bool | None = None) -> str:
    if q != q.strip() and stripped_query_correct:
        return "search.whitespace-trim"
    if inner_match_correct is False:
        # even the exact text of a title, taken from inside it, does not find that title
        return "search.substring-match"
    core = q.strip()
    if core.lower() != core.upper():
        return "search.case-insensitive"
    return "search.result-set"
