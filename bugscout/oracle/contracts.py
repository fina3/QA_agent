"""Product contracts the oracle enforces. Families/severities here are the oracle's own taxonomy
(they are not read from the hidden bug catalog)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Contract:
    prefix: str
    family: str
    severity: str
    expected: str


CONTRACTS: list[Contract] = [
    Contract("validation.title-blank", "validation", "medium", "Whitespace-only titles are rejected"),
    Contract("validation.title-length", "validation", "low", "Titles longer than 200 characters are rejected"),
    Contract("validation.title-ok", "validation", "high", "Valid titles are accepted"),
    Contract("notify.toast-matches-outcome", "notification", "medium", "Toast kind matches whether the save succeeded"),
    Contract("keyboard.escape-closes-dialog", "keyboard", "medium", "Escape closes the open dialog"),
    Contract("layout.card-title-overflow", "ui-rendering", "low", "Task card content stays inside the card"),
    Contract("export.csv-roundtrip", "export", "medium", "Exported CSV parses back to the visible task data"),
    Contract("keyboard.escape-preserves-view", "keyboard", "medium", "Escape closes the dialog and changes nothing else"),
    Contract("export.row-membership", "export", "high", "Export contains exactly the project's live tasks"),
    Contract("aggregate.count-scope", "aggregation", "low", "Column badges count every live task regardless of search/filter"),
    Contract("undo.stack-order", "undo", "high", "Undo restores the most recently deleted task"),
    Contract("bulk.side-effect", "state-transition", "high", "Bulk update changes only the status"),
    Contract("client.stale-badges", "client-state", "medium", "Column badges reflect accepted edits without a reload"),
    Contract("client.view-state", "client-state", "medium", "The board shows the search/filter the user selected"),
    Contract("keyboard.escape-dismisses-toast", "keyboard", "low", "Escape closes the dialog and dismisses the toast"),
    Contract("export.field-fidelity", "export", "medium", "Every exported field equals the stored value"),
    Contract("query.stale-read", "caching", "high", "Board queries reflect every accepted write"),
    Contract("undo.over-restore", "undo", "high", "Undo restores only the most recently deleted task"),
    Contract("sort.filtered-order", "sorting", "medium", "A filtered column keeps the HIGH > MEDIUM > LOW, then id order"),
    Contract("sort.tie-break", "sorting", "medium", "Tasks of equal priority are ordered by id"),
    Contract("client.view-scope", "client-state", "medium", "Every card shown matches the search/filter shown"),
    Contract("client.undo-availability", "client-state", "low", "Undo is offered only while a deletion can be undone"),
    Contract("bulk.unselected-target", "state-transition", "high", "Bulk update changes only the selected tasks"),
    Contract("search.substring-match", "search", "medium", "Search matches the query anywhere in the title"),
    Contract("duplicate.copy-count", "data-fidelity", "medium", "Duplicate creates exactly one copy"),
    Contract("delete.not-removed", "deletion", "high", "A confirmed delete removes the task"),
    Contract("bulk.status-value", "state-transition", "high", "Bulk update sets the status that was chosen"),
    Contract("client.view-not-refreshed", "client-state", "medium", "Actions that change the task set reload the board"),
    Contract("aggregate.column-count", "aggregation", "low", "Column badges equal the number of live tasks per status"),
    Contract("sort.priority-order", "sorting", "medium", "Tasks are ordered HIGH > MEDIUM > LOW, then by id"),
    Contract("search.", "search", "medium", "Search is a trimmed, case-insensitive title substring match"),
    Contract("filter.status-membership", "filtering", "medium", "Status filter shows exactly that status (ALL = every task)"),
    Contract("delete.", "deletion", "high", "Delete removes exactly the confirmed task"),
    Contract("undo.", "undo", "medium", "Undo restores the deleted task unchanged"),
    Contract("duplicate.", "data-fidelity", "medium", "Duplicate copies every field"),
    Contract("create.", "data-fidelity", "medium", "Created task stores exactly the submitted values"),
    Contract("edit.", "state-transition", "high", "Edits persist and change only the edited field"),
    Contract("bulk.", "state-transition", "high", "Bulk update changes every selected task"),
    Contract("persistence.", "persistence", "high", "Persisted data matches the accepted writes"),
    Contract("client.", "client-state", "medium", "UI reflects server data"),
]


def contract_for(fingerprint: str) -> Contract:
    for c in CONTRACTS:
        if fingerprint.startswith(c.prefix):
            return c
    return Contract("unknown", "unknown", "medium", "")
