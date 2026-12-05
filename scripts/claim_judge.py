"""LLM-as-judge scoring of the LLM tester's own bug claims (Wang et al., arXiv 2512.08944 sec 3.3:
decompose a response into atomic claims, verify each independently, report claim-level accuracy and
claim count side by side so that "say less" cannot pass for "be more accurate").

Per episode, every non-empty ``suspected_bug`` the tester wrote is sent to a judge model together with
the ground truth for that scenario (summaries of the injected bugs, from the evaluator-side split
manifest + catalog). The tester never saw this; only the judge does. The judge splits the claims into
distinct atomic bug claims and labels each SUPPORTED (it describes one of the injected bugs; the bug id
is given) or UNSUPPORTED (anything else, including real-looking app behaviour that is not an injected
bug, design disagreements and harness artefacts).

usage: python scripts/claim_judge.py RUN_DIR [--model sonnet]   -> RUN_DIR/claim_judgement.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

JUDGE = """You are grading the bug reports written by an automated tester of a task-board web app.
GROUND TRUTH - the only bugs injected into this app instance:
{truth}

The tester's bug claims, in the order written (one per line, many are repeats or paraphrases):
{claims}

1. Merge repeats/paraphrases and split compound claims, producing the list of DISTINCT atomic bug claims.
2. Label each: SUPPORTED if it describes one of the ground-truth bugs above (give its id), otherwise
   UNSUPPORTED (wrong, a design opinion, or a real-looking behaviour that is not in the ground truth).
   Be strict: a claim is SUPPORTED only if a developer reading it would be pointed at that injected bug.
3. For each distinct claim, list the numbers of the tester's lines it came from.
Reply with ONLY JSON:
{{"claims": [{{"claim": "<short>", "label": "SUPPORTED"|"UNSUPPORTED", "bug": "<id or empty>", "src": [<line numbers>]}}]}}"""


def ask(prompt: str, model: str) -> dict:
    from bugscout import llm_cli  # runs outside any git tree (no repository context)
    raw, meta = llm_cli.call(prompt, model=model, tools=None)
    return llm_cli.last_json(raw, ("claims",)) or {"claims": [], "error": (raw or meta.get("error", ""))[-300:]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--extra-truth", action="append", default=[],
                    help="ID=summary of a confirmed real bug present in every instance (e.g. found outside the catalog)")
    ap.add_argument("--out", default="claim_judgement.json")
    ap.add_argument("--only", choices=["diff", "solo"],
                    help="judge only the claims that scripts/replay_verify.py verified (diff or solo filter)")
    ap.add_argument("--verification", default="replay_verification.json")
    ap.add_argument("--steps", default="llm/llm_steps.jsonl", help="claim log inside RUN_DIR (same schema for tester, observer, rules)")
    a = ap.parse_args()
    run = Path(a.run_dir)
    man = json.loads((run / "manifest.json").read_text())
    from bugscout.scenarios import SPLIT_FILES
    split_file = SPLIT_FILES[man["split"]]
    allowed = None
    if a.only:
        ver = json.loads((run / a.verification).read_text())["claims"]
        allowed = {(c["episode_seed"], c["step"]) for c in ver if c[f"{a.only}_verified"]}
    eps = {int(e["episode_seed"]): e for e in yaml.safe_load((ROOT / "configs/splits" / split_file).read_text())["episodes"]}
    cat = yaml.safe_load((ROOT / "configs/bug_catalog.yaml").read_text())["bugs"]
    by_ep: dict[int, list[str]] = defaultdict(list)
    steps: dict[int, int] = defaultdict(int)
    src_steps: dict[int, list[int]] = defaultdict(list)
    line_steps: dict[int, list[int]] = defaultdict(list)  # the claim log's step id of each judged line
    for line in (run / a.steps).read_text().splitlines():
        r = json.loads(line)
        steps[r["episode_seed"]] += 1
        c = ((r.get("reply") or {}).get("suspected_bug") or "").strip()
        if c and (allowed is None or (r["episode_seed"], r["step"]) in allowed):
            by_ep[r["episode_seed"]].append(c)
            src_steps[r["episode_seed"]].append(r.get("claim_after", r["step"] - 1))
            line_steps[r["episode_seed"]].append(r["step"])
    out = {"run": run.name, "steps_file": a.steps, "judge_model": a.model, "extra_truth": a.extra_truth, "only": a.only, "episodes": {}}
    for seed in sorted(steps):
        e = eps[seed]
        extra = [x.split("=", 1) for x in a.extra_truth]
        truth = "\n".join([f"- {b}: {cat[b]['summary']}" for b in e["bugs"]] + [f"- {i}: {t}" for i, t in extra]) \
            or "(none: this is a clean instance)"
        claims = by_ep.get(seed, [])
        j = ask(JUDGE.format(truth=truth, claims="\n".join(f"{i+1}. {c}" for i, c in enumerate(claims)) or "(none)"),
                a.model) if claims else {"claims": []}
        out["episodes"][e["scenario_public_id"]] = {"injected": e["bugs"], "steps": steps[seed], "episode_seed": seed,
                                                     "steps_with_claim": len(claims), "judgement": j,
                                                     "claim_after": src_steps.get(seed, []),
                                                     "claim_steps": line_steps.get(seed, [])}
        print(e["scenario_public_id"], e["bugs"], len(claims), "->",
              [(c.get("label", "?")[0], c.get("bug", "")) for c in j.get("claims", [])], flush=True)
    atoms = [c for v in out["episodes"].values() for c in v["judgement"].get("claims", [])]
    sup = [c for c in atoms if c.get("label") == "SUPPORTED"]
    named = sum(len({c.get("bug") for c in v["judgement"].get("claims", []) if c.get("label") == "SUPPORTED"}
                    & set(v["injected"])) for v in out["episodes"].values())
    injected = sum(len(v["injected"]) for v in out["episodes"].values())
    n_ep = len(out["episodes"])
    out["totals"] = {
        "episodes": n_ep,
        "steps_with_claim_share": round(sum(v["steps_with_claim"] for v in out["episodes"].values())
                                        / max(1, sum(v["steps"] for v in out["episodes"].values())), 3),
        "distinct_claims": len(atoms), "distinct_claims_per_episode": round(len(atoms) / max(1, n_ep), 2),
        "supported": len(sup), "claim_precision": round(len(sup) / max(1, len(atoms)), 3),
        "injected_bugs_correctly_named": named, "injected_bugs": injected,
        "claim_recall": round(named / max(1, injected), 3),
    }
    out["totals"]["extra_truth_claims"] = sum(1 for c in sup if c.get("bug") not in cat)
    (run / a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out["totals"], indent=1))


if __name__ == "__main__":
    main()
