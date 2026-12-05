"""LLM observer: the LLM watches another policy drive the app and reports anything unexpected. It never
chooses actions (conditions C/D of configs/sealed4_plan.yaml: Hybrid drives, LLM observes).

Inputs per action, kept to what the LLM *tester* gets so the two can be compared: screenshots of the
screen before and after the action (read with the Read tool), what the action did and what was
typed/chosen (touched tasks named by visible title, never by id), the downloaded CSV if any (<= 60
lines), and the observer's own notes so far. No bug ids, oracle output or catalog.

The observer wraps ``executor.execute`` but only acts while ``registry.current`` is its own policy
name, so other policies sharing the browser are untouched. Every call's cost is logged.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from bugscout import llm_cli
from bugscout.llm_agent import CAUTION, DESCRIPTIONS
from bugscout.rl.actions import A

PROMPT = """You are an expert QA engineer watching an automated test driver use TaskFlow, a task-board web
app, in a real browser. You do NOT choose actions; the driver does. Your job is to notice REAL bugs:
wrong or lost data, the wrong task affected, counts that don't match, changes not persisted after
reload, validation gaps, misleading messages, export problems, layout or keyboard problems, things
that only break after a sequence of operations.

Action {step} of {budget} just happened: {action} ({desc}){params}
Screen BEFORE this action: {before}
Screen AFTER this action: {after}
Read both screenshots with the Read tool and compare them.
{csv}
Your notes on the earlier actions:
{history}

Ask yourself: what should this action have done? Did the AFTER screen (or the CSV) contradict that,
or contradict something established earlier in your notes?

{caution}Reply with ONLY one JSON object, no prose before or after:
{{"observation": "<what changed that matters, max 25 words>", "suspected_bug": "<a specific bug you now believe exists, or empty>"}}"""

CSV_LINES = 60


class Registry:
    """Which policy is currently being evaluated (set by Tracked.reset)."""

    current: str | None = None
    seed: int | None = None


class Tracked:
    """Wraps any policy so the registry knows whose episode is running."""

    def __init__(self, policy: Any, name: str, registry: Registry) -> None:
        self.policy, self.name, self.registry = policy, name, registry

    def reset(self, episode_seed: int) -> None:
        self.registry.current = self.name
        self.policy.reset(episode_seed)

    def act(self, obs: np.ndarray, mask: np.ndarray) -> int:
        return int(self.policy.act(obs, mask))


class LLMObserver:
    def __init__(self, executor: Any, work_dir: Path, registry: Registry, owner: str, *, model: str = "sonnet",
                 budget: int = 35, timeout_s: int = 240, runner: Any = None) -> None:
        self.runner = runner  # if given, its ``confirming`` flag pauses the observer (confirmation replays)
        self.ex, self.work_dir, self.registry, self.owner = executor, Path(work_dir), registry, owner
        self.model, self.budget, self.timeout_s = model, budget, timeout_s
        self.caution = CAUTION["v3"]
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.work_dir / "observer_steps.jsonl"
        self.llm_cwd = llm_cli.linked_workdir("observer", {"shots": self.work_dir / "shots"})  # outside git
        self.episode_seed: int | None = None
        orig = executor.execute

        def execute(action: int, params: dict[str, Any]) -> Any:
            if self.registry.current != self.owner or self.step >= self.budget or \
                    (self.runner is not None and self.runner.confirming):
                return orig(action, params)
            titles = {c.id: c.title for c in executor.observe().cards}
            if self.step == 0:
                executor.screenshot(str(self._shot(0)))
            out = orig(action, params)
            self.step += 1
            executor.screenshot(str(self._shot(self.step)))
            self._observe(A(action), params, titles, out.csv_text)
            return out

        executor.execute = execute

    def reset(self, episode_seed: int) -> None:
        self.episode_seed, self.step, self.history, self.t0 = episode_seed, 0, [], time.monotonic()

    def _shot(self, k: int) -> Path:
        return self.work_dir / "shots" / f"e{self.episode_seed}_after{k:02d}.png"

    def _observe(self, a: A, params: dict[str, Any], titles: dict[int, str], csv_text: str | None) -> None:
        p = {k: v for k, v in params.items() if k not in ("task_id", "ids", "index", "description")}
        if "task_id" in params:
            p["task"] = titles.get(params["task_id"], "?")
        if "ids" in params:
            p["tasks"] = [titles.get(i, "?") for i in params["ids"]]
        ptxt = f" -> {json.dumps(p, ensure_ascii=False)[:200]}" if p else ""
        csv = ""
        if csv_text:
            lines = csv_text.splitlines()
            more = (f" ({len(lines)} lines in total; first {CSV_LINES} shown)" if len(lines) > CSV_LINES
                    else f" (all {len(lines)} lines)")
            csv = f"\nCSV downloaded by this action{more}:\n" + "\n".join(lines[:CSV_LINES]) + "\n"
        rel = lambda k: str(self._shot(k).relative_to(self.work_dir))  # noqa: E731
        prompt = PROMPT.format(step=self.step, budget=self.budget, action=a.name, desc=DESCRIPTIONS[a], params=ptxt,
                               before=rel(self.step - 1), after=rel(self.step), csv=csv,
                               history="\n".join(self.history) or "(nothing yet)", caution=self.caution)
        raw, meta = llm_cli.call(prompt, model=self.model, cwd=self.llm_cwd, timeout_s=self.timeout_s)
        reply = llm_cli.last_json(raw, ("suspected_bug",))
        obs_txt = (reply or {}).get("observation", "") if reply else "(no reply)"
        self.history.append(f"{self.step}. {a.name}{ptxt} | saw: {obs_txt}")
        rec = {"episode_seed": self.episode_seed, "step": self.step, "claim_after": self.step, "action": a.name,
               "reply": reply, "raw": None if reply else raw[-500:], "t_s": round(time.monotonic() - self.t0, 1),
               "llm": meta}
        with self.log_path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
