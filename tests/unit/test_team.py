"""QA-team study plumbing that needs no browser or LLM."""

from __future__ import annotations

from pathlib import Path

import pytest

from bugscout import llm_cli
from bugscout.team.cu_browser import CUBrowser, control_key
from bugscout.team.planner import FALLBACK, mission_text


def test_control_key_ignores_numbers_and_long_text() -> None:
    assert control_key({"tag": "button", "role": "", "label": "Select TF-12"}) == "button//select tf-#"
    assert control_key({"tag": "button", "role": "", "label": "x" * 40}) == "button//[long text]"
    assert control_key({"tag": "input", "type": "text", "label": "Search tasks"}) == "input/text/search tasks"


def test_render_elements_numbers_from_one_and_shows_state() -> None:
    txt = CUBrowser.render_elements([
        {"tag": "input", "type": "checkbox", "label": "Select A", "checked": False},
        {"tag": "select", "label": "Status", "value": "DONE", "options": ["Backlog", "Done (selected)"]},
        {"tag": "button", "label": "Apply", "disabled": True, "in_view": False},
    ])
    lines = txt.splitlines()
    assert lines[0].startswith("[1] input[checkbox]") and "unchecked" in lines[0]
    assert "options=Backlog | Done (selected)" in lines[1]
    assert "disabled" in lines[2] and "fold" in lines[2]


def test_worker_reply_parser_takes_the_outer_object() -> None:
    raw = 'thinking... {"note": "n", "suspected_bug": "", "next": {"action": "click", "ref": 3}}'
    j = llm_cli.last_json(raw, ("note", "next"))
    assert j is not None and j["next"] == {"action": "click", "ref": 3}


def test_mission_text_lists_checks() -> None:
    t = mission_text({"name": "Search", "focus": "search works", "checklist": ["type x", "clear it"]})
    assert "1. type x" in t and "2. clear it" in t and "Search" in t
    assert "general" in mission_text(FALLBACK)


def test_llm_cli_refuses_git_cwd(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    with pytest.raises(llm_cli.GitContextError):
        llm_cli.call("x", model="sonnet", cwd=tmp_path)


def test_linked_workdir_is_outside_git_and_links(tmp_path: Path) -> None:
    d = llm_cli.linked_workdir("t", {"shots": tmp_path / "shots"})
    assert not llm_cli.in_git_tree(d)
    assert (d / "shots").resolve() == (tmp_path / "shots").resolve()
