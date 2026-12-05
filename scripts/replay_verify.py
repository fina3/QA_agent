"""Replay verification of the LLM tester's bug claims (no ground truth involved).

For every non-empty ``suspected_bug`` the tester wrote at step s, the tester's own action sequence is
replayed in a fresh browser, up to the screen the tester was looking at (s-1 actions), on two builds:

  * the build under test (same scenario, same data), and
  * a known-good reference build (same data, no injected changes) - the "last good release" a real
    QA team diffs against.

A fresh verifier model, which never saw the tester's reasoning, gets the claim, the actions, and the
visible evidence from both builds (board text, column badges, toast/search/filter state, CSV, and a
screenshot), labelled X/Y in a seeded random order, and says for each build whether the evidence
shows the claimed bug. Outcomes per claim:

  diff-verified : shown on the build under test AND not shown on the reference  (primary filter)
  solo-verified : shown on the build under test (ignores the reference)          (secondary filter)

Bug ids, the catalog and the oracle are never read; the reference build is the controller's
no-mutation reset. Limitation: a bug that is also in the reference build (e.g. U0) is never
diff-verified.

usage: python -I scripts/replay_verify.py RUN_DIR [--model sonnet] [--workers 3]
       -> RUN_DIR/replay_verification.json
"""

from __future__ import annotations

import argparse
import json
import random
import secrets
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bugscout import llm_cli  # noqa: E402
from bugscout.executors.base import PublicUIState  # noqa: E402
from bugscout.executors.browser import AppServer, BrowserActionExecutor, HttpController, HttpProbe  # noqa: E402
from bugscout.harness import EpisodeRunner  # noqa: E402
from bugscout.rl.actions import A  # noqa: E402
from bugscout.scenarios import FixedScenarioSource, Scenario, SealedBugs  # noqa: E402

VERIFY = """You are verifying a bug report about TaskFlow, a task-board web app. Two builds of the app,
X and Y, were started with the same data and driven through exactly the same actions. One of them may
contain regressions; you are not told which. Judge each build ONLY from its evidence below.

BUG REPORT (written by a tester who was looking at the screen right after the last action):
"{claim}"

ACTIONS PERFORMED (identical on both builds):
{actions}

{evidence}

For each build: does its evidence show the reported bug? YES only if the evidence itself demonstrates
the reported misbehaviour; NO if the evidence shows correct behaviour or nothing that matches;
UNCLEAR if the evidence cannot tell. A screenshot can be read with the Read tool if the text is not
enough (e.g. layout problems).
Reply with ONLY JSON: {{"X": "YES"|"NO"|"UNCLEAR", "Y": "YES"|"NO"|"UNCLEAR", "why": "<one sentence>"}}"""


def render_state(s: dict[str, Any]) -> str:
    cols: dict[str, list[str]] = defaultdict(list)
    for c in s["cards"]:
        cols[c["status"]].append(f"    - {c['title']!r} | priority {c['priority']} | assignee {c['assignee'] or '-'}"
                                 f" | due {c['due_date'] or '-'} | tags {','.join(c['tags']) or '-'}")
    lines = [f"  column badges: BACKLOG {s['counts'][0]}, IN_PROGRESS {s['counts'][1]}, BLOCKED {s['counts'][2]},"
             f" DONE {s['counts'][3]}",
             f"  search box: {s['search']!r}; status filter: {s['filter'] or 'none'}; dialog open: {s['modal'] or 'none'}"
             + (" (shows a validation error)" if s["modal_error"] else "")
             + f"; toast: {s['toast_kind'] or 'none'}; undo available: {s['can_undo']}"]
    for st in ("BACKLOG", "IN_PROGRESS", "BLOCKED", "DONE"):
        lines.append(f"  {st} cards shown ({len(cols[st])}):")
        lines += cols[st] or ["    (none)"]
    return "\n".join(lines)


def replay(server: AppServer, scenario: Scenario, actions: list[int], keep: set[int], shot_dir: Path,
           tag: str) -> dict[int, dict[str, Any]]:
    """Fresh reset + replay. Returns evidence after k actions for every k in ``keep`` (k=0: start)."""
    ex = BrowserActionExecutor(server)
    runner = EpisodeRunner(HttpController(server), ex, HttpProbe(server))
    out: dict[int, dict[str, Any]] = {}
    try:
        state: PublicUIState = runner.reset(scenario)
        csv: str | None = None

        def grab(k: int) -> None:
            shot = shot_dir / f"{tag}_after{k:02d}.png"
            ex.screenshot(str(shot))
            out[k] = {"state": state.to_json(), "csv": csv, "screenshot": str(shot)}

        if 0 in keep:
            grab(0)
        for k, a in enumerate(actions, 1):
            rec = runner.step(a)
            state = runner.state
            csv = rec.outcome.csv_text if rec.outcome is not None else None
            if rec.outcome is not None and rec.outcome.harness_error:
                out[k] = {"harness_error": rec.outcome.harness_error}
                break
            if k in keep:
                grab(k)
    finally:
        ex.close()
    return out


def evidence_block(label: str, ev: dict[int, dict[str, Any]], k: int) -> str:
    if k not in ev or "state" not in ev[k]:
        return f"BUILD {label}: replay failed (no evidence)."
    parts = [f"BUILD {label}"]
    if k - 1 in ev and "state" in ev[k - 1]:
        parts.append(f" screen before the last action:\n{render_state(ev[k - 1]['state'])}")
    parts.append(f" screen after the last action (what the tester saw):\n{render_state(ev[k]['state'])}")
    if ev[k].get("csv"):
        parts.append(" CSV downloaded by the last action:\n" + "\n".join("    " + x for x in ev[k]["csv"].splitlines()[:80]))
    parts.append(f" screenshot: shots/{Path(ev[k]['screenshot']).name}")
    return "\n".join(parts)


def last_verdict(raw: str) -> dict[str, Any]:
    return llm_cli.last_json(raw, ("X", "Y")) or {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--out", default="replay_verification.json")
    ap.add_argument("--steps", default="llm/llm_steps.jsonl",
                    help="claim log inside RUN_DIR (tester: llm/llm_steps.jsonl; observer: observer/observer_steps.jsonl)")
    a = ap.parse_args()
    run = Path(a.run_dir)
    man = json.loads((run / "manifest.json").read_text())
    scen = {s.public.episode_seed: s for s in FixedScenarioSource(man["split"], allow_sealed=True)}
    steps: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for line in (run / a.steps).read_text().splitlines():
        r = json.loads(line)
        steps[r["episode_seed"]].append(r)
    vdir = run / ("verify" if a.steps.startswith("llm/") else "verify_" + Path(a.steps).parent.name)
    vdir.mkdir(exist_ok=True)
    (vdir / "shots").mkdir(exist_ok=True)
    shot_names: dict[str, dict[str, str]] = {}
    jobs: list[dict[str, Any]] = []
    replay_cost: dict[int, dict[str, Any]] = {}
    server = AppServer().start()
    try:
        for seed, recs in steps.items():
            recs.sort(key=lambda r: r["step"])
            actions = [int(A[r["action"]]) for r in recs]
            # k = number of actions after which the screen the claim is about was shown
            claims = [(r["step"], r.get("claim_after", r["step"] - 1), ((r.get("reply") or {}).get("suspected_bug") or "").strip())
                      for r in recs]
            claims = [(s, k, c) for s, k, c in claims if c]
            if not claims:
                continue
            keep = {j for _, k, _ in claims for j in (k - 1, k) if j >= 0}
            sc = scen[seed]
            ref = Scenario(sc.public, SealedBugs(()))  # known-good reference build: same data, no mutations
            sid = sc.public.scenario_public_id
            t_r = time.monotonic()
            # neutral file names: before 2026-12-04 they ended in _sut/_ref, which told the verifier which build
            # was under test (see docs/EVALUATION_PROTOCOL.md); the mapping is kept for audit only
            tags = {b: f"s{secrets.token_hex(6)}" for b in ("sut", "ref")}
            shot_names[sid] = tags
            ev_sut = replay(server, sc, actions[:max(keep)], keep, vdir / "shots", tags["sut"])
            ev_ref = replay(server, ref, actions[:max(keep)], keep, vdir / "shots", tags["ref"])
            replay_cost[seed] = {"actions": 2 * max(keep), "seconds": round(time.monotonic() - t_r, 1)}
            names = [r["action"] for r in recs]
            for s, k, c in claims:
                rng = random.Random(f"{a.seed}:{seed}:{s}")
                sut_label = rng.choice("XY")
                ref_label = "Y" if sut_label == "X" else "X"
                blocks = sorted([(sut_label, evidence_block(sut_label, ev_sut, k)),
                                 (ref_label, evidence_block(ref_label, ev_ref, k))])
                acts = "\n".join(f"  {i}. {n}" for i, n in enumerate(names[:k], 1)) or "  (none: the app was just opened)"
                jobs.append({"scenario": sid, "episode_seed": seed, "step": s, "claim": c, "sut_label": sut_label,
                             "prompt": VERIFY.format(claim=c, actions=acts, evidence="\n\n".join(b for _, b in blocks))})
            print(sid, "replayed;", len(claims), "claims", flush=True)
    finally:
        server.stop()

    (vdir / "shot_names.json").write_text(json.dumps(shot_names, indent=1))
    llm_dir = llm_cli.linked_workdir("verify", {"shots": vdir / "shots"})  # outside git

    def run_job(j: dict[str, Any]) -> dict[str, Any]:
        raw, meta = llm_cli.call(j.pop("prompt"), model=a.model, cwd=llm_dir)
        v = llm_cli.last_json(raw, ("X", "Y")) or {}
        j["llm"] = meta
        ref_label = "Y" if j["sut_label"] == "X" else "X"
        sut, ref = str(v.get(j["sut_label"], "")).upper(), str(v.get(ref_label, "")).upper()
        j.update(verdict=v, raw=None if v else raw, sut=sut, ref=ref,
                 solo_verified=sut == "YES", diff_verified=sut == "YES" and ref == "NO")
        print(j["scenario"], j["step"], sut, ref, j["claim"][:70], flush=True)
        return j

    with ThreadPoolExecutor(a.workers) as pool:
        results = list(pool.map(run_job, jobs))
    results.sort(key=lambda j: (j["scenario"], j["step"]))
    n = len(results)
    out = {"run": run.name, "steps_file": a.steps, "verifier_model": a.model, "seed": a.seed, "claims": results,
           "replay_cost": {str(k): v for k, v in replay_cost.items()},
           "totals": {"claims": n, "solo_verified": sum(j["solo_verified"] for j in results),
                      "diff_verified": sum(j["diff_verified"] for j in results),
                      "unparsed": sum(1 for j in results if not j["verdict"]),
                      "replay_actions": sum(v["actions"] for v in replay_cost.values()),
                      "replay_seconds": round(sum(v["seconds"] for v in replay_cost.values()), 1),
                      "verifier_llm_seconds": round(sum(j["llm"]["latency_s"] for j in results), 1),
                      "verifier_cost_usd": round(sum(j["llm"].get("cost_usd") or 0 for j in results), 4)}}
    (run / a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out["totals"]))


if __name__ == "__main__":
    main()
