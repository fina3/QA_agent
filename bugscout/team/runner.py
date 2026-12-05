"""Runs one condition of the QA-team study on one scenario (configs/team_plan.yaml).

  solo     1 worker, general mission, the whole action budget
  swarm    K workers in parallel, the SAME general mission, budget/K actions each
  planned  1 planner maps the app (map_budget actions) and writes K specialised missions;
           K workers run them in parallel with (budget - map_budget)/K actions each

Every worker (and the planner) gets its own fresh app instance with the same scenario (same data,
same injected bugs); workers never share state. Total browser actions per scenario are equal across
conditions. LLM calls: one per action plus one final look per worker, plus the planner's planning call.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from bugscout.scenarios import Scenario
from bugscout.team.cu_browser import CUBrowser
from bugscout.team.planner import mission_text, plan
from bugscout.team.worker import GENERAL_MISSION, Worker

CONDITIONS = ("solo", "swarm", "planned")


def _run_worker(name: str, scenario: Scenario, out: Path, mission: str, budget: int, model: str,
                t0: float) -> dict[str, Any]:
    b = CUBrowser(scenario, out / "shots")
    try:
        b.start()
        w = Worker(name, b, out, mission=mission, budget=budget, model=model)
        recs = w.run(t0)
        return {"worker": name, "actions": len(w.actions), "calls": len(recs), "error": None}
    except Exception as e:
        return {"worker": name, "actions": 0, "calls": 0, "error": f"{type(e).__name__}: {e}"[:300]}
    finally:
        b.close()


def run_condition(scenario: Scenario, condition: str, out: Path, *, budget: int, team: int, map_budget: int,
                  model: str = "sonnet") -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    missions: list[tuple[str, str, int]]
    plan_info: dict[str, Any] = {}
    if condition == "solo":
        missions = [("w1", GENERAL_MISSION, budget)]
    elif condition == "swarm":
        missions = [(f"w{i + 1}", GENERAL_MISSION, budget // team) for i in range(team)]
    elif condition == "planned":
        per = (budget - map_budget) // team
        b = CUBrowser(scenario, out / "shots")
        try:
            b.start()
            ms, recs, rec = plan(b, out, n=team, map_budget=map_budget, worker_budget=per, model=model)
        finally:
            b.close()
        plan_info = {"planner_actions": len(recs), "plan_seconds": round(time.monotonic() - t0, 1),
                     "missions": [m.get("name", "") for m in ms], "plan_parsed": rec["raw"] is None}
        (out / "missions.json").write_text(json.dumps(ms, indent=1, ensure_ascii=False))
        missions = [(f"w{i + 1}", mission_text(m), per) for i, m in enumerate(ms)]
    else:
        raise ValueError(condition)
    with ThreadPoolExecutor(len(missions)) as pool:
        results = list(pool.map(lambda m: _run_worker(m[0], scenario, out, m[1], m[2], model, t0), missions))
    summary = {"scenario": scenario.public.scenario_public_id, "episode_seed": scenario.public.episode_seed,
               "condition": condition, "wall_clock_s": round(time.monotonic() - t0, 1), "workers": results,
               "worker_budgets": [m[2] for m in missions], **plan_info}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    return summary
