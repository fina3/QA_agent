"""A general computer-use QA worker: Claude looks at the page (screenshot + numbered elements + text),
chooses one generic browser action at a time, and reports suspected bugs. Used by every condition of
the QA-team study (configs/team_plan.yaml); conditions differ only in the MISSION text and the budget.

One LLM call per action, plus one final look after the last action (so every action's result is seen).
A claim written at call k is about the screen after the first k-1 actions (``claim_after``).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from bugscout import llm_cli
from bugscout.team.cu_browser import CUBrowser

GENERAL_MISSION = """Find as many real bugs in this web app as you can. Explore it like an experienced
manual tester would: try its features, edge cases and sequences of operations, and check that what
the app shows stays consistent and correct."""

CAUTION = """About suspected_bug: report a bug ONLY when what you can see (screenshot, page text, CSV,
your notes) directly contradicts what the app should do. Name the action, what you expected and what
you saw. If you are unsure, keep testing instead of reporting; an empty suspected_bug is the normal
case. Do not report design opinions, missing features you merely expected, or a slow/odd test harness.
Report each bug once; do not repeat a bug you already reported."""

PROMPT = """You are an expert QA engineer testing a web app in a real browser (1280x800 viewport).
YOUR MISSION:
{mission}

{progress}
Screenshot of the CURRENT screen (read it with the Read tool): {shot}
Current URL path: {url}
Interactive elements on the current screen:
{elements}

Visible page text{trunc}:
{text}
{last}{csv}
Your notes so far:
{notes}

{caution}
{ask}"""

ASK_ACT = """Choose the NEXT action. Allowed actions (ref = element number above):
  {{"action": "click", "ref": N}}
  {{"action": "type", "ref": N, "text": "...", "submit": false}}   (replaces the field's content; submit=true presses Enter)
  {{"action": "select", "ref": N, "option": "<option text>"}}
  {{"action": "press", "key": "Escape"|"Enter"|"Tab"|"Control+z"|..., "ref": N (optional)}}
  {{"action": "scroll", "dy": 600}}    {{"action": "reload"}}    {{"action": "wait"}}
Reply with ONLY one JSON object, no prose before or after:
{{"note": "<what you saw and what you are testing now, max 30 words>",
 "suspected_bug": "<a specific bug you now believe exists, or empty>", "next": {{"action": ...}}}}"""

ASK_FINAL = """Your action budget is used up; this is your final look at the result of your last action.
Reply with ONLY one JSON object, no prose before or after:
{{"note": "<what the last action did, max 30 words>", "suspected_bug": "<a specific bug you now believe exists, or empty>"}}"""

CSV_LINES = 60


class Worker:
    """Runs one worker's whole episode on its own app instance. Thread-safe (no shared state)."""

    def __init__(self, name: str, browser: CUBrowser, work_dir: Path, *, mission: str, budget: int,
                 model: str = "sonnet", timeout_s: int = 240, report_bugs: bool = True,
                 final_look: bool = True) -> None:
        self.name, self.b, self.work_dir = name, browser, Path(work_dir)
        self.mission, self.budget, self.model, self.timeout_s = mission, budget, model, timeout_s
        self.report_bugs, self.final_look = report_bugs, final_look
        self.shots = self.work_dir / "shots"
        self.llm_cwd = llm_cli.linked_workdir(f"w-{name}", {"shots": self.shots})
        self.log_path = self.work_dir / f"{name}.jsonl"
        self.notes: list[str] = []
        self.actions: list[dict[str, Any]] = []

    def run(self, t0: float | None = None) -> list[dict[str, Any]]:
        t0 = time.monotonic() if t0 is None else t0
        last_txt, csv = "", None
        recs = []
        for k in range(self.budget + (1 if self.final_look else 0)):
            final = k == self.budget
            shot = self.shots / f"{self.name}_{k:02d}.png"
            obs = self.b.observe(shot)
            reply, raw, meta = self._ask(obs, shot, k, last_txt, csv, final)
            rec: dict[str, Any] = {"worker": self.name, "call": k + 1, "claim_after": k, "reply": reply,
                                   "raw": None if reply else raw[-400:], "llm": meta,
                                   "t_s": round(time.monotonic() - t0, 1), "screenshot": shot.name}
            if not self.report_bugs and reply:
                reply["suspected_bug"] = ""
            note = (reply or {}).get("note", "(no reply)")
            if final:
                self.notes.append(f"{k + 1}. (final look) saw: {note}")
            else:
                act = (reply or {}).get("next") or {"action": "wait"}
                if not isinstance(act, dict):
                    act = {"action": "wait"}
                res = self.b.act(act)
                rec["act"] = res["record"]
                rec["act_ok"], rec["act_error"] = res["ok"], res["error"]
                self.actions.append(res["record"])
                csv = res["csv"]
                desc = json.dumps({x: y for x, y in res["record"].items() if x not in ("path", "control", "tag")},
                                  ensure_ascii=False)[:160]
                last_txt = f"Result of your last action {desc}: " + ("done" if res["ok"] else f"FAILED ({res['error']})")
                self.notes.append(f"{k + 1}. {note} -> did {desc}" + ("" if res["ok"] else " [failed]"))
            recs.append(rec)
            with self.log_path.open("a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return recs

    def _ask(self, obs: dict[str, Any], shot: Path, k: int, last_txt: str, csv: str | None,
             final: bool) -> tuple[dict[str, Any] | None, str, dict[str, Any]]:
        csv_txt = ""
        if csv:
            lines = csv.splitlines()
            csv_txt = (f"\nCSV downloaded by your last action ({len(lines)} lines"
                       + (f", first {CSV_LINES} shown" if len(lines) > CSV_LINES else "") + "):\n"
                       + "\n".join(lines[:CSV_LINES]) + "\n")
        progress = (f"You have used all {self.budget} actions." if final
                    else f"This is action {k + 1} of your budget of {self.budget}.")
        prompt = PROMPT.format(mission=self.mission.strip(), progress=progress, shot=f"shots/{shot.name}",
                               url=obs["url_path"], elements=CUBrowser.render_elements(obs["elements"]),
                               trunc=" (truncated)" if obs["text_truncated"] else "", text=obs["text"],
                               last=(last_txt + "\n") if last_txt else "", csv=csv_txt,
                               notes="\n".join(self.notes[-40:]) or "(nothing yet)",
                               caution=CAUTION if self.report_bugs else "Do not report bugs in this phase; leave suspected_bug empty.",
                               ask=ASK_FINAL if final else ASK_ACT)
        raw, meta = llm_cli.call(prompt, model=self.model, cwd=self.llm_cwd, timeout_s=self.timeout_s)
        need = ("note",) if final else ("note", "next")
        return llm_cli.last_json(raw, need), raw, meta
