"""Replay verification of QA-team bug claims (no ground truth involved), same design as
scripts/replay_verify.py but for generic computer-use action logs.

For every claim a worker wrote after k actions, the worker's first k actions are replayed (by their
recorded structural locators) in fresh browsers on two builds with the same data: the build under
test and the known-good reference build (no injected changes). A fresh verifier model gets the claim,
the actions, and the evidence from both builds (page text, interactive elements, CSV, a screenshot
with a neutral file name) labelled X/Y in a seeded random order. diff-verified = shown on the build
under test and not on the reference.

Also writes RUN_DIR/team_claims_<condition>.jsonl (all worker calls of that condition, in the claim
log schema scripts/claim_judge.py reads; step = 1000 * worker index + call).

usage: python -I scripts/team_verify.py RUN_DIR [--conditions solo,swarm,planned] [--workers 4]
"""

# ruff: noqa: B023  (the closures are consumed inside their own loop iteration)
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
from bugscout.scenarios import FixedScenarioSource, Scenario, SealedBugs  # noqa: E402
from bugscout.team.cu_browser import CUBrowser  # noqa: E402

VERIFY = """You are verifying a bug report about a web app. Two builds of the app, X and Y, were started
with the same data and driven through exactly the same browser actions. One of them may contain
regressions; you are not told which. Judge each build ONLY from its evidence below.

BUG REPORT (written by a tester looking at the screen right after the last action):
"{claim}"

ACTIONS PERFORMED (identical on both builds):
{actions}

{evidence}

For each build: does its evidence show the reported bug? YES only if the evidence itself demonstrates
the reported misbehaviour; NO if the evidence shows correct behaviour or nothing that matches;
UNCLEAR if the evidence cannot tell. Read a screenshot with the Read tool if the text is not enough.
Reply with ONLY JSON: {{"X": "YES"|"NO"|"UNCLEAR", "Y": "YES"|"NO"|"UNCLEAR", "why": "<one sentence>"}}"""


def describe(r: dict[str, Any]) -> str:
    d = {k: v for k, v in r.items() if k not in ("path", "control", "tag")}
    return json.dumps(d, ensure_ascii=False)[:200]


def replay(scenario: Scenario, acts: list[dict[str, Any]], keep: set[int], shot_dir: Path, tag: str) -> dict[int, Any]:
    out: dict[int, Any] = {}
    b = CUBrowser(scenario, shot_dir)
    try:
        b.start()

        def grab(k: int, csv: str | None, err: str | None) -> None:
            shot = shot_dir / f"{tag}_{k:02d}.png"
            o = b.observe(shot)
            out[k] = {"text": o["text"], "elements": CUBrowser.render_elements(o["elements"]), "csv": csv,
                      "screenshot": shot.name, "action_error": err}

        if 0 in keep:
            grab(0, None, None)
        for k, r in enumerate(acts, 1):
            res = b.perform(r)
            if k in keep:
                grab(k, res["csv"], res["error"])
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"[:200]
    finally:
        b.close()
    return out


def evidence(label: str, ev: dict[Any, Any], k: int) -> str:
    if k not in ev:
        return f"BUILD {label}: replay failed (no evidence)."
    e = ev[k]
    parts = [f"BUILD {label}"]
    if e.get("action_error"):
        parts.append(f" the last action failed on this build: {e['action_error']}")
    if k - 1 in ev:
        parts.append(f" visible page text BEFORE the last action:\n{ev[k - 1]['text']}")
    parts.append(f" interactive elements after the last action:\n{e['elements']}")
    parts.append(f" visible page text after the last action:\n{e['text']}")
    if e.get("csv"):
        parts.append(" CSV downloaded by the last action:\n" + "\n".join("    " + x for x in e["csv"].splitlines()[:80]))
    parts.append(f" screenshot after the last action: shots/{e['screenshot']}")
    return "\n".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--conditions", default="solo,swarm,planned")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=2029)
    a = ap.parse_args()
    run = Path(a.run_dir)
    man = json.loads((run / "manifest.json").read_text())
    scen = {s.public.scenario_public_id: s for s in FixedScenarioSource(man["split"], allow_sealed=True)}
    for cond in a.conditions.split(","):
        vdir = run / f"verify_{cond}"
        (vdir / "shots").mkdir(parents=True, exist_ok=True)
        claims_out, jobs, replays = [], [], []
        for sdir in sorted(p for p in (run / cond).iterdir() if p.is_dir() and ".aborted" not in p.name):
            sc = scen[sdir.name]
            seed = sc.public.episode_seed
            for wi, wlog in enumerate(sorted(sdir.glob("w*.jsonl")), 1):
                recs = [json.loads(x) for x in wlog.read_text().splitlines()]
                acts = [r["act"] for r in recs if "act" in r]
                cl = []
                for r in recs:
                    c = ((r.get("reply") or {}).get("suspected_bug") or "").strip()
                    step = 1000 * wi + r["call"]
                    claims_out.append({"episode_seed": seed, "step": step, "claim_after": r["claim_after"],
                                       "worker": r["worker"], "t_s": r["t_s"], "reply": {"suspected_bug": c}})
                    if c:
                        cl.append((step, r["claim_after"], c))
                if cl:
                    replays.append((sc, sdir.name, wlog.stem, acts, cl))
        (run / f"team_claims_{cond}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in claims_out))
        names: dict[str, dict[str, str]] = {}

        def do_replay(item: tuple[Any, ...]) -> list[dict[str, Any]]:
            sc, sid, wname, acts, cl = item
            keep = {j for _, k, _ in cl for j in (k - 1, k) if j >= 0}
            kmax = max(keep)
            tags = {b: f"s{secrets.token_hex(6)}" for b in ("sut", "ref")}
            names[f"{sid}/{wname}"] = tags
            t = time.monotonic()
            ev_s = replay(sc, acts[:kmax], keep, vdir / "shots", tags["sut"])
            ev_r = replay(Scenario(sc.public, SealedBugs(())), acts[:kmax], keep, vdir / "shots", tags["ref"])
            secs = round(time.monotonic() - t, 1)
            out = []
            for step, k, c in cl:
                rng = random.Random(f"{a.seed}:{sid}:{step}")
                sut_l = rng.choice("XY")
                ref_l = "Y" if sut_l == "X" else "X"
                blocks = sorted([(sut_l, evidence(sut_l, ev_s, k)), (ref_l, evidence(ref_l, ev_r, k))])
                acts_txt = "\n".join(f"  {i}. {describe(r)}" for i, r in enumerate(acts[:k], 1)) or "  (none: the app was just opened)"
                out.append({"scenario": sid, "episode_seed": sc.public.episode_seed, "worker": wname, "step": step,
                            "claim_after": k, "claim": c, "sut_label": sut_l,
                            # replay cost is booked once per (worker log), on its first claim
                            "replay_actions": 2 * kmax if step == cl[0][0] else 0,
                            "replay_seconds": secs if step == cl[0][0] else 0.0,
                            "prompt": VERIFY.format(claim=c, actions=acts_txt, evidence="\n\n".join(b for _, b in blocks))})
            print(cond, sid, wname, "replayed", len(cl), "claims", flush=True)
            return out

        with ThreadPoolExecutor(a.workers) as pool:
            for lst in pool.map(do_replay, replays):
                jobs += lst
        (vdir / "shot_names.json").write_text(json.dumps(names, indent=1))
        llm_dir = llm_cli.linked_workdir(f"tverify-{cond}", {"shots": vdir / "shots"})

        def judge(j: dict[str, Any]) -> dict[str, Any]:
            raw, meta = llm_cli.call(j.pop("prompt"), model=a.model, cwd=llm_dir)
            v = llm_cli.last_json(raw, ("X", "Y")) or {}
            ref_l = "Y" if j["sut_label"] == "X" else "X"
            sut, ref = str(v.get(j["sut_label"], "")).upper(), str(v.get(ref_l, "")).upper()
            j.update(llm=meta, verdict=v, raw=None if v else raw[-300:], sut=sut, ref=ref,
                     solo_verified=sut == "YES", diff_verified=sut == "YES" and ref == "NO")
            return j

        with ThreadPoolExecutor(a.workers) as pool:
            results = sorted(pool.map(judge, jobs), key=lambda j: (j["scenario"], j["step"]))
        tot = {"claims": len(results), "diff_verified": sum(j["diff_verified"] for j in results),
               "solo_verified": sum(j["solo_verified"] for j in results),
               "unparsed": sum(not j["verdict"] for j in results),
               "replay_actions": sum(j["replay_actions"] for j in results),
               "replay_seconds": round(sum(j["replay_seconds"] for j in results), 1),
               "verifier_llm_seconds": round(sum((j["llm"] or {}).get("latency_s") or 0 for j in results), 1),
               "verifier_cost_usd": round(sum((j["llm"] or {}).get("cost_usd") or 0 for j in results), 3)}
        by: dict[str, int] = defaultdict(int)
        for j in results:
            by[f"{j['sut']}/{j['ref']}"] += 1
        tot["sut_ref_counts"] = dict(by)
        (run / f"team_verification_{cond}.json").write_text(json.dumps(
            {"run": run.name, "condition": cond, "verifier_model": a.model, "seed": a.seed, "claims": results,
             "totals": tot}, indent=1, ensure_ascii=False))
        print(cond, json.dumps(tot), flush=True)


if __name__ == "__main__":
    main()
