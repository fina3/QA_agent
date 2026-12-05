# BugScout

**CPU-only reinforcement learning for autonomous GUI QA, executed on Namespace Devboxes.**

A DQN policy (Stable-Baselines3, MLP, CPU) chooses among 18 semantic QA actions on **TaskFlow**, a
React + FastAPI task board with 20 injectable defects. Playwright performs each action as real
clicks and typing in Chromium. An independent oracle verifies findings against a separately
written reference contract and confirms each one by replaying from a reset. Training runs on a
fast in-process adapter whose parity with the real browser is tested. Final held-out evaluation
runs real browsers on ephemeral Namespace Devboxes.

> **Result (see [docs/RESULTS.md](docs/RESULTS.md)):** on unseen bug templates in real Chromium on
> 2 Devboxes, the trained DQN found 4.07 verified defects / 100 actions vs heuristic 6.71,
> coverage 4.86 and random 4.00. Paired bootstrap: it loses to the heuristic and to coverage, and
> is inconclusive vs random. The infrastructure works; the learned policy did not beat a good
> checklist. **v2:** a checklist + state-graph exploration hybrid beat the checklist on a fresh,
> independently authored held-out set (+0.36 defects/100, CI [+0.07, +0.71]). Not claimed: that the model reads screenshots, or any LLM/VLM fine-tuning.

![dashboard](artifacts/examples/dashboard.png)

## Quick start (CPU only)

```bash
make bootstrap          # Python 3.11 venv from requirements.lock, Playwright Chromium, frontend build
make test               # unit + integration + orchestration + statistical (82 tests)
make test-browser       # Playwright E2E + browser-only reachability (real Chromium)
make test-parity        # fast vs browser adapter, 100 deterministic action sequences
make lint               # ruff + mypy (+ tsc if node_modules present)
make train-smoke        # 5k DQN steps on CPU (~4 s) -> artifacts/runs/<run>/models/{best,final}.zip
make train SEED=222 STEPS=150000
make eval-local MODEL=artifacts/models/best.zip     # 4 policies, validation split, fast adapter
make eval-devbox                                     # DRY RUN: same pipeline via LocalProvider
ALLOW_NAMESPACE_BILLING=1 make eval-devbox LIVE=1   # real Devboxes, split sealed2 (SPLIT=sealed for v1)
make dashboard          # http://127.0.0.1:8050
make demo               # one live real-browser episode streamed into the dashboard
make cleanup            # list owned bugscout-* devboxes > 2h old (YES=1 expires them)
```

Local browser runs bind 127.0.0.1 ports. In a sandbox that blocks local binding, allow it
(Claude Code: `sandbox.network.allowLocalBinding: true`).

## CLI

`python -m bugscout.cli …` (also installed as `bugscout`):

```
app serve --port 8000
suite generate --split {validation,sealed,sealed2,sealed3,sealed4,sealed5} --seed N --episodes N  # refuses to overwrite frozen manifests
suite validate --split {train,validation,sealed,sealed2,sealed3,sealed4,sealed5}  # red/green reachability per template
train --config configs/train.yaml [--seed N] [--steps N] [--no-shaping]
evaluate --policy random|heuristic|coverage|dqn [--model M] --split S --episodes N --executor fast|browser
         [--provider local|namespace --workers 2 --live]
report --run-dir artifacts/runs/<id>
parity --sequences 100
demo [--provider namespace --live] [--split sealed --scenario-index 35]
dashboard
devboxes list-owned | cleanup-owned --older-than 2h [--yes]
```

## Layout

| path | what |
|---|---|
| `app/backend` | TaskFlow API (FastAPI + SQLite), mutation knobs, token-protected control plane on a separate port |
| `app/frontend` | React/TypeScript UI (`dist/` committed) |
| `configs/` | train/eval/devbox configs, **internal** `bug_catalog.yaml`, frozen splits, `frozen_candidates.yaml` |
| `bugscout/executors` | `PublicUIState`, fast adapter, Playwright adapter, parity harness |
| `bugscout/oracle` | independent reference model, invariants/localisation, fingerprints, findings |
| `bugscout/rl` | 18 actions, observations, rewards, Gym env, policies, DQN training, evaluation |
| `bugscout/orchestration` | provider protocol, Namespace CLI + local providers, coordinator, worker, reaper |
| `bugscout/telemetry`, `bugscout/dashboard` | JSONL records, metrics + bootstrap, reports, dashboard |
| `docs/` | architecture, ADRs, security, evaluation protocol, Devbox runbook, reproducibility, demo script, limitations, results |
| `artifacts/examples/` | curated, sanitized evidence from the real runs (labelled) |

Inspect a captured trace: `npx playwright show-trace artifacts/examples/trace_sealed_dqn.zip`.
