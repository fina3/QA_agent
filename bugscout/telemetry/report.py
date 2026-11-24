"""Reports and plots generated only from recorded run files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from bugscout.telemetry.aggregate import summarize
from bugscout.telemetry.logging import read_jsonl


def _default_pairs() -> list[list[str]]:
    import yaml

    cfg = yaml.safe_load((Path(__file__).resolve().parents[2] / "configs" / "eval.yaml").read_text())
    pairs: list[list[str]] = cfg["evaluation"].get("comparison_pairs", [])
    return pairs



def plot_training(run_dir: str | Path) -> Path | None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    run_dir = Path(run_dir)
    tr = read_jsonl(run_dir / "train_episodes.jsonl")
    va = read_jsonl(run_dir / "validation.jsonl")
    if not tr:
        return None

    def smooth(xs: list[float], k: int = 50) -> list[float]:
        out, acc = [], 0.0
        for i, x in enumerate(xs):
            acc += x
            if i >= k:
                acc -= xs[i - k]
            out.append(acc / min(i + 1, k))
        return out

    t = [r["timestep"] for r in tr]
    fig, ax = plt.subplots(2, 2, figsize=(11, 7))
    ax[0][0].plot(t, smooth([r["return"] for r in tr]), color="#4f46e5")
    ax[0][0].set_title("Training episode return (50-ep mean)")
    ax[0][1].plot(t, smooth([r["verified_unique"] for r in tr]), color="#059669")
    ax[0][1].set_title("Verified unique defects / training episode")
    ax[1][0].plot(t, smooth([r["workflows"] for r in tr]), color="#d97706", label="workflows")
    ax2 = ax[1][0].twinx()
    ax2.plot(t, [r["epsilon"] for r in tr], color="#64748b", ls="--", label="epsilon")
    ax[1][0].set_title("Workflow coverage (solid) and epsilon (dashed)")
    if va:
        ax[1][1].plot([r["timestep"] for r in va], [r["verified_unique_defects_per_100_actions"] for r in va],
                      marker="o", color="#dc2626")
    ax[1][1].set_title("Validation (B11-B13): verified defects / 100 actions")
    for a in ax.flat:
        a.set_xlabel("timestep")
        a.grid(alpha=0.25)
    fig.tight_layout()
    out = run_dir / "training_curves.png"
    fig.savefig(out, dpi=110)
    plt.close(fig)
    return out


def build_report(run_dir: str | Path) -> dict[str, Any]:
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text()) if (run_dir / "manifest.json").exists() else {}
    eps = read_jsonl(run_dir / "episodes.jsonl")
    summary = summarize(eps, manifest.get("strata"), resamples=manifest.get("bootstrap_resamples", 2000),
                        pairs=manifest.get("comparison_pairs") or _default_pairs())
    summary["run_id"] = manifest.get("run_id", run_dir.name)
    summary["split"] = manifest.get("split")
    summary["executor"] = manifest.get("executor")
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    (run_dir / "REPORT.md").write_text(render_markdown(summary, manifest))
    plot_comparison(run_dir, summary)
    return summary


def plot_comparison(run_dir: Path, summary: dict[str, Any]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pol = summary["policies"]
    if not pol:
        return
    names = list(pol)
    vals = [pol[n].get("verified_unique_defects_per_100_actions", 0) for n in names]
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.bar(names, vals, color=["#4f46e5" if n == "dqn" else "#94a3b8" for n in names])
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:.2f}", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("verified defects / 100 actions")
    ax.set_title(f"{summary.get('split')} · {summary.get('executor')} · n={pol[names[0]].get('episodes')} ep/policy")
    fig.tight_layout()
    fig.savefig(run_dir / "comparison.png", dpi=110)
    plt.close(fig)


def render_markdown(s: dict[str, Any], manifest: dict[str, Any]) -> str:
    lines = [f"# BugScout evaluation report — `{s.get('run_id')}`", ""]
    lines.append(f"Using data available as of the start of each episode (fresh seeded app) to evaluate policies over "
                 f"{manifest.get('max_actions', 35)}-action episodes on split **{s.get('split')}** with the "
                 f"**{s.get('executor')}** executor.")
    lines.append("")
    if s.get("executor") == "fast":
        lines.append("> Fast-simulator results. They do not substantiate claims about real GUI testing; only "
                     "browser runs on the sealed split do.")
        lines.append("")
    lines.append("| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | "
                 "mean actions→1st | valid frac | harness errors |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for n, m in s["policies"].items():
        if not m.get("episodes"):
            continue
        lines.append(f"| {n} | {m['episodes']} | {m['verified_unique_defects_per_100_actions']} | "
                     f"{m['recall_detectable']} ({m['unique_root_causes']}/{m['detectable_denominator']}) | "
                     f"{m['false_positive_rate']} | {m['unmapped_verified_findings']} | "
                     f"{m['mean_actions_to_first_defect']} | {m['mean_valid_action_fraction']} | {m['harness_errors']} |")
    lines += ["", "## Paired comparisons (bootstrap over scenarios, 95% CI)", ""]
    for k, c in s["comparisons"].items():
        if c.get("n_pairs"):
            lines.append(f"- **{k}**: Δ defects/100 = {c['diff_defects_per_100']} CI {c['ci95']} — "
                         f"{c['verdict']} ({c['label']}, n={c['n_pairs']}; W/L/T {c['wins']}/{c['losses']}/{c['ties']})")
    lines += ["", "## Per-template recall", ""]
    bugs = sorted({b for m in s["policies"].values() for b in m.get("per_bug_recall", {})})
    lines.append("| template | " + " | ".join(s["policies"]) + " |")
    lines.append("|---|" + "---|" * len(s["policies"]))
    for b in bugs:
        row = [f"{m['per_bug_recall'][b]['found']}/{m['per_bug_recall'][b]['of']}" if b in m.get("per_bug_recall", {})
               else "–" for m in s["policies"].values()]
        lines.append(f"| {b} | " + " | ".join(row) + " |")
    if any("strata" in m for m in s["policies"].values()):
        lines += ["", "## Strata (recall)", ""]
        for n, m in s["policies"].items():
            st = m.get("strata", {})
            lines.append(f"- {n}: " + "; ".join(f"{k} {v['found']}/{v['of']}" for k, v in st.items()))
    lines += ["", "## Reproducibility", "", "```json", json.dumps(
        {k: manifest.get(k) for k in ("run_id", "started_at", "git_sha", "split", "split_manifest_sha256",
                                      "bug_catalog_sha256", "checkpoint", "checkpoint_sha256", "executor",
                                      "provider", "order_seed", "baseline_seed", "browser_version")}, indent=2),
              "```", ""]
    return "\n".join(lines)
