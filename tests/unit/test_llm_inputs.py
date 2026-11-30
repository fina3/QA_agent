"""LLM tester prompt inputs: v1/v2 unchanged; v3 names touched tasks by title and shows the full CSV.
No model is called (the CLI call is stubbed)."""

import importlib.util
from pathlib import Path

import numpy as np

from bugscout.executors.base import CardView, PublicUIState, StepOutcome
from bugscout.llm_agent import LLMTesterPolicy
from bugscout.rl.actions import A

ROOT = Path(__file__).resolve().parents[2]


class FakeExec:
    def __init__(self):
        self.state = PublicUIState(cards=(CardView(7, "BACKLOG", "Fix login", "LOW", "ann", None, ()),
                                          CardView(9, "BACKLOG", "Write docs", "LOW", "bob", None, ())))

    def execute(self, action, params):
        csv = "\n".join(["id,title"] + [f"{i},t{i}" for i in range(30)]) if action == A.RELOAD_AND_INSPECT else None
        return StepOutcome(valid=True, params=params, csv_text=csv)

    def observe(self):
        return self.state

    def screenshot(self, path):
        return path


def _prompts(tmp_path, version):
    ex = FakeExec()
    pol = LLMTesterPolicy(ex, tmp_path / version, prompt_version=version)
    seen = []
    pol._ask = lambda p: (seen.append(p), ({"action": "RELOAD_AND_INSPECT"}, "", 0.0))[1]
    mask = np.zeros(len(A), dtype=bool)
    mask[[A.BULK_UPDATE_TWO_TASKS, A.RELOAD_AND_INSPECT]] = True
    pol.act(None, mask)
    ex.execute(A.BULK_UPDATE_TWO_TASKS, {"ids": [7, 9], "status": "DONE"})
    pol.act(None, mask)
    ex.execute(A.RELOAD_AND_INSPECT, {})
    pol.act(None, mask)
    return seen


def test_v3_names_tasks_and_shows_full_csv(tmp_path):
    p = _prompts(tmp_path, "v3")
    assert '"tasks": ["Fix login", "Write docs"]' in p[1] and "7" not in p[1].split("Your log so far")[1].split("\n")[1]
    assert "(all 31 lines)" in p[2] and "29,t29" in p[2]


def test_v2_inputs_unchanged(tmp_path):
    p = _prompts(tmp_path, "v2")
    assert '"tasks"' not in p[1] and '"ids"' not in p[1]
    assert "(first lines)" in p[2] and "13,t13" not in p[2] and "12,t12" in p[2]


def test_verifier_takes_last_json():
    spec = importlib.util.spec_from_file_location("rv", ROOT / "scripts" / "replay_verify.py")
    rv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rv)
    raw = 'first {"X": "NO", "Y": "NO"} hmm. Correcting:\n{"X": "YES", "Y": "NO", "why": "a {b}"}'
    assert rv.last_verdict(raw) == {"X": "YES", "Y": "NO", "why": "a {b}"}
    assert rv.last_verdict("no json") == {}
