"""LLM tester policy (computer-use style): Claude looks at a screenshot of the real browser, reasons
like a QA engineer and picks one of the same 18 semantic actions the other policies use.

Fairness: the same action vocabulary, the same 35-action budget, and the same independent oracle
scoring as every other policy. What differs is the input (a screenshot instead of 67 numbers, plus the
agent's own running notes, the concrete values typed and the downloaded CSV, all of which a human
tester would see) and the decision-maker (an LLM instead of a rule or a small network).

The model runs through the local ``claude`` CLI (``claude -p``), i.e. the user's subscription; no
API key is used. The agent never sees bug ids, the oracle or the catalog. Its own bug claims are
logged separately so they can be compared with the oracle afterwards.
"""

from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path
from typing import Any

import numpy as np

from bugscout import llm_cli
from bugscout.rl.actions import A

DESCRIPTIONS: dict[A, str] = {
    A.OPEN_BOARD: "click the Board nav link (closes any open dialog; clears search and status filter)",
    A.OPEN_TASK_FROM_VISIBLE_LIST: "open the FIRST visible task card in its edit dialog",
    A.OPEN_NEXT_VISIBLE_TASK: "open the NEXT visible task card (cycles through cards) in its edit dialog",
    A.CLOSE_DIALOG: "press the Escape key to close the open dialog",
    A.CREATE_TASK_VALID: "create a task with a normal title, assignee, due date and two tags",
    A.CREATE_TASK_EMPTY_TITLE: "try to create a task whose title is only spaces",
    A.CREATE_TASK_LONG_TITLE: "try to create a task with a very long title (160-230 chars, one unbroken word)",
    A.EDIT_TASK_TITLE: "in the open task dialog, change the title (variant: suffix/unicode/punctuation/blank/201 chars) and save",
    A.SET_TASK_STATUS_NEXT: "in the open task dialog, move status to the next column and save",
    A.SET_TASK_PRIORITY_HIGH: "in the open task dialog, set priority HIGH and save",
    A.DUPLICATE_TASK: "in the open task dialog, click Duplicate",
    A.DELETE_TASK_WITH_CONFIRM: "in the open task dialog, click Delete and confirm",
    A.UNDO_LAST_DELETE: "click Undo for the last delete",
    A.SEARCH_CASE_VARIANT: "search for a word from a visible title with its letter case flipped",
    A.SEARCH_WITH_WHITESPACE: "search for a word from a visible title padded with spaces",
    A.APPLY_STATUS_FILTER: "click the next status filter chip (cycles BACKLOG, IN_PROGRESS, BLOCKED, DONE, ALL)",
    A.BULK_UPDATE_TWO_TASKS: "select two visible tasks with checkboxes and bulk-set their status",
    A.RELOAD_AND_INSPECT: "reload the page, then export CSV (you will be shown the first lines of the CSV)",
}

PROMPT = """You are an expert QA engineer testing TaskFlow, a task-board web app, in a real browser.
Goal: find as many REAL bugs as possible within a budget of {budget} actions. Each action you pick is
performed for you with real clicks/typing. Bugs can be anywhere: wrong or lost data, the wrong task
affected, counts that don't match, changes not persisted after reload, validation gaps, misleading
messages, export problems, layout or keyboard problems, things that only break after a sequence of
operations.

This is step {step} of {budget}. Read the screenshot of the CURRENT screen with the Read tool:
{shot}
{csv}
Your log so far (action -> what was typed/chosen -> your note):
{history}

Actions available right now (pick exactly one NAME):
{actions}

Think like a tester: what does this app promise? Which promises have you not tested yet? Did anything
on screen contradict what should have happened after your last action? Prefer probes that verify an
effect (e.g. change something, then reload/undo/filter/export to check it) and follow up on anything
suspicious; don't repeat the same thing without a reason.

{caution}Reply with ONLY one JSON object, no prose before or after:
{{"action": "NAME", "reason": "<one sentence>", "observation": "<what on this screen matters, max 25 words>", "suspected_bug": "<a specific bug you now believe exists, or empty>"}}"""


# v2 adds only an explicit abstention instruction (Wang et al., arXiv 2512.08944 sec 5.2: models
# abstain reliably only when the prompt says so explicitly). Everything else is identical to v1.
CAUTION = {
    "v1": "",
    "v3": None,  # filled below: v3 = v2 wording + two input fixes (see V3_INPUT_FIXES)
    "v2": """About suspected_bug: report a bug ONLY when what you can see (screenshot, CSV, your log) directly
contradicts what should have happened. If you are not sure, leave it EMPTY - an empty field is much
better than a wrong report. Do not repeat a bug you already reported in an earlier step; leave it empty
instead. Disagreeing with a design choice is not a bug.

""",
}
CAUTION["v3"] = CAUTION["v2"]
# v3 also fixes two input defects of v1/v2 that caused false alarms in the v2 run (RESULTS sec 0c):
# the CSV was cut to 14 lines ("export omits task") and the tasks touched by an action were hidden
# (bulk ids stripped). v3 shows up to 60 CSV lines with the total line count, and names the tasks an
# action touched by their visible titles. No ids, oracle data or bug information are added.
CSV_LINES = {"v1": 14, "v2": 14, "v3": 60}


class LLMTesterPolicy:
    name = "llm"

    def __init__(self, executor: Any, work_dir: Path, *, model: str = "sonnet", seed: int = 7,
                 budget: int = 35, timeout_s: int = 240, prompt_version: str = "v1") -> None:
        self.ex, self.work_dir, self.model, self.seed = executor, Path(work_dir), model, seed
        self.budget, self.timeout_s = budget, timeout_s
        self.caution = CAUTION[prompt_version]
        self.csv_lines = CSV_LINES[prompt_version]
        self.show_titles = prompt_version == "v3"
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.work_dir / "llm_steps.jsonl"
        self.llm_cwd = llm_cli.linked_workdir("tester", {"shots": self.work_dir / "shots"})  # outside git
        self._last: dict[str, Any] | None = None
        orig = executor.execute

        def execute(action: int, params: dict[str, Any]) -> Any:  # capture what was typed + CSV
            titles = {c.id: c.title for c in executor.observe().cards} if self.show_titles else {}
            out = orig(action, params)
            self._last = {"params": params, "csv": out.csv_text, "titles": titles}
            return out

        executor.execute = execute
        self.reset(0)

    def reset(self, episode_seed: int) -> None:
        self.episode_seed = episode_seed
        self.step = 0
        self.history: list[str] = []
        self.rng = random.Random(hash((self.seed, episode_seed)) & 0xFFFFFFFF)
        self._last = None
        self._pending: dict[str, Any] | None = None
        self.t0 = time.monotonic()
        self._meta: dict[str, Any] = {}

    def _ask(self, prompt: str) -> tuple[dict[str, Any] | None, str, float]:
        # cost/token logging goes through bugscout.llm_cli; reply parsing is unchanged from v1-v3
        raw, self._meta = llm_cli.call(prompt, model=self.model, cwd=self.llm_cwd, timeout_s=self.timeout_s)
        secs = self._meta["latency_s"]
        if self._meta.get("error"):
            return None, self._meta["error"], secs
        m = re.search(r"\{.*\}", raw, re.S)
        try:
            return (json.loads(m.group(0)) if m else None), raw, secs
        except json.JSONDecodeError:
            return None, raw, secs

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        # finish the previous log line with what was actually typed/chosen
        if self._pending is not None and self._last is not None:
            p = {k: v for k, v in self._last["params"].items() if k not in ("task_id", "ids", "index")}
            if self.show_titles:  # name the touched tasks by the titles the user saw (never by id)
                t = self._last.get("titles", {})
                prm = self._last["params"]
                if "task_id" in prm:
                    p["task"] = t.get(prm["task_id"], "?")
                if "ids" in prm:
                    p["tasks"] = [t.get(i, "?") for i in prm["ids"]]
            self.history[-1] += f" -> {json.dumps(p, ensure_ascii=False)[:160]}"
        self.step += 1
        shot = self.work_dir / "shots" / f"e{self.episode_seed}_s{self.step:02d}.png"
        self.ex.screenshot(str(shot))
        csv = ""
        if self._last and self._last.get("csv"):
            lines = self._last["csv"].splitlines()
            if not self.show_titles:  # v1/v2: unchanged wording
                more = " (first lines)"
            elif len(lines) > self.csv_lines:
                more = f" ({len(lines)} lines in total; first {self.csv_lines} shown)"
            else:
                more = f" (all {len(lines)} lines)"
            csv = f"\nCSV downloaded by your last action{more}:\n" + "\n".join(lines[:self.csv_lines]) + "\n"
        valid = [A(i) for i in np.flatnonzero(mask)]
        prompt = PROMPT.format(budget=self.budget, step=self.step, shot=shot.name if shot.parent == self.work_dir
                               else str(shot.relative_to(self.work_dir)), csv=csv,
                               history="\n".join(self.history) or "(nothing yet)",
                               actions="\n".join(f"- {a.name}: {DESCRIPTIONS[a]}" for a in valid),
                               caution=self.caution)
        reply, raw, secs = self._ask(prompt)
        names = {a.name: a for a in valid}
        choice = names.get(str((reply or {}).get("action", "")).strip())
        fallback = choice is None
        if choice is None:  # unparseable/invalid reply: seeded random valid action, logged as fallback
            choice = self.rng.choice(valid)
        note = "" if fallback else f"{(reply or {}).get('reason', '')} | saw: {(reply or {}).get('observation', '')}"
        self.history.append(f"{self.step}. {choice.name}" + (" (fallback)" if fallback else f" | {note}"))
        self._pending = {"action": choice.name}
        rec = {"episode_seed": self.episode_seed, "step": self.step, "screenshot": str(shot), "valid": [a.name for a in valid],
               "action": choice.name, "fallback": fallback, "reply": reply, "raw": None if reply else raw[-500:],
               "latency_s": round(secs, 1), "claim_after": self.step - 1,
               "t_s": round(time.monotonic() - self.t0, 1), "llm": self._meta}
        with self.log_path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return int(choice)
