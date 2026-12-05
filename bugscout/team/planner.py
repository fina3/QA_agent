"""Planner for the "planned" condition of the QA-team study: it first maps the app with a few
exploration actions (counted in the team's action budget; it reports no bugs), then writes N
specialised test missions with concrete checklists, one per worker.

The planner sees exactly what workers see (screenshot, elements, page text) and nothing else: no bug
information, no catalog, no knowledge of the test harness.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bugscout import llm_cli
from bugscout.team.cu_browser import CUBrowser
from bugscout.team.worker import Worker

MAP_MISSION = """You are the lead of a QA team. Before assigning work, map this web app quickly: visit
its main screens, open its dialogs and controls, and note every feature, input, view and data
operation you find (what it is for, what data it touches). Do NOT hunt for bugs yet. Close dialogs
you open (cancel; do not save changes you do not need)."""

PLAN = """You are the lead of a QA team testing a web app in a real browser. You mapped the app with
{n_map} actions; your notes:
{notes}

Current screen (read the screenshot with the Read tool): shots/{shot}
Interactive elements on the current screen:
{elements}

Visible page text:
{text}

Now split the testing between {n} testers. Each tester works ALONE on their OWN fresh copy of the app
(same starting data; they cannot see each other) with a budget of {budget} browser actions (click,
type, select, press a key, scroll, reload). Testers report bugs they see.

Write {n} missions so that together they cover the app's features and the most bug-prone behaviour
with as little overlap as possible: base them on the features you found and on where bugs are most
likely (wrong or lost data, inconsistent views, validation, persistence, edge cases, sequences of
operations). Each mission: a focus area and a concrete checklist of 4-8
checks that fit in {budget} actions; each check says what to do and what correct behaviour looks like.

Reply with ONLY JSON: {{"missions": [{{"name": "<short>", "focus": "<one sentence>", "checklist": ["<check>", ...]}}]}}"""


def mission_text(m: dict[str, Any]) -> str:
    checks = "\n".join(f"  {i}. {c}" for i, c in enumerate(m.get("checklist", []), 1))
    return (f"You are one tester of a QA team. Your assigned area: {m.get('name', '')} - {m.get('focus', '')}\n"
            f"Work through this checklist (adapt it to what you actually find; when it is done, keep testing\n"
            f"your area more deeply - edge cases and sequences of operations):\n{checks}\n"
            f"Other testers cover other areas; stay on yours.")


FALLBACK = {"name": "general", "focus": "find bugs anywhere in the app", "checklist": []}


def plan(browser: CUBrowser, work_dir: Path, *, n: int, map_budget: int, worker_budget: int,
         model: str = "sonnet") -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Returns (missions, exploration log records, planning-call record)."""
    w = Worker("planner", browser, work_dir, mission=MAP_MISSION, budget=map_budget, model=model,
               report_bugs=False, final_look=False)
    recs = w.run()
    shot = w.shots / "planner_plan.png"
    obs = browser.observe(shot)
    prompt = PLAN.format(n_map=map_budget, notes="\n".join(w.notes) or "(none)", shot=shot.name,
                         elements=CUBrowser.render_elements(obs["elements"]), text=obs["text"], n=n,
                         budget=worker_budget)
    raw, meta = llm_cli.call(prompt, model=model, cwd=w.llm_cwd, timeout_s=300)
    j = llm_cli.last_json(raw, ("missions",)) or {}
    missions = [m for m in j.get("missions", []) if isinstance(m, dict)][:n]
    missions += [FALLBACK] * (n - len(missions))
    rec = {"worker": "planner", "call": "plan", "missions": missions, "raw": None if j else raw[-600:], "llm": meta}
    with (Path(work_dir) / "planner.jsonl").open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return missions, recs, rec
