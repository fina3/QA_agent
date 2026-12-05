# BugScout

**A test lab for autonomous QA agents: reinforcement learning, checklists and Claude, on CPUs.**

BugScout plants known bugs in **TaskFlow** (a React + FastAPI task board) and measures how well
different agents find them in a real Chromium browser. An independent oracle and an LLM judge score
the agents; the agents never see either. Every headline result comes from a held-out bug set written
blind by a separate agent, with the analysis plan committed before the bugs entered the repo
(`configs/*_plan.yaml`). Full numbers and caveats: [docs/RESULTS.md](docs/RESULTS.md).

| study | held-out set | question | answer |
|---|---|---|---|
| RL (DQN, PPO) | `sealed`, `sealed2` | can a small RL policy trained on CPU beat a hand-written checklist? | no: the checklist wins; RL is level with random |
| checklist + exploration ("hybrid") | `sealed2` | does exploring unvisited screens after the checklist help? | yes, +0.36 defects/100 actions, CI [+0.07, +0.71] |
| Claude as the tester | `sealed3` | can its bug claims be trusted if each one is replayed on a bug-free build? | replay filtering raised precision 24% -> 74% at no recall cost; Claude found fewer bugs/100 actions than hybrid |
| hybrid drives, Claude watches | `sealed4` | does splitting driving, observing and verifying beat Claude end to end? | yes: 93% precision and more correct reports than Claude driving itself; rules alone had the best recall at $0 |
| QA team (planner + 4 agents) | `sealed5` | at equal action budget, does a planner with specialised checklists beat 1 agent or 4 generic agents? | no: 4 generic parallel agents found the most verified bugs (26 vs planned 22 vs solo 20 of 47); the planner cut duplicate work (overlap 0.23 vs 0.68) and parallel agents were ~3× faster (RESULTS §0f) |

Caveat: in the sealed3/sealed4 replay verifier, screenshot file names revealed which build was under
test; see `docs/EVALUATION_PROTOCOL.md` (fixed in 658b914). Claude also found a real, unplanted bug
(U0: column counts go stale after a single-task edit; `scripts/check_stale_counts.py`).

**Runs where:** training on a laptop CPU (a DQN trains 150k steps in about 2 minutes); the first two
browser evaluations on 2 Namespace Devboxes; the Claude studies in local Chromium. Claude is called
through the `claude -p` CLI (subscription; no API key), always from a directory outside any git
repository (`bugscout/llm_cli.py`).

![dashboard](artifacts/examples/dashboard.png)

## Claude studies

```bash
scripts/run_qa4.sh SPLIT N RUN_ID          # sealed4 design: tester, observer, rule observer, replay, judge, metrics
scripts/run_team.sh SPLIT N RUN_ID [60]    # QA team: solo / swarm / planned, replay, judge, metrics
```

| path | what |
|---|---|
| `bugscout/llm_agent.py`, `bugscout/observer.py` | Claude as tester (18 semantic actions) and as passive observer |
| `bugscout/team/` | general computer-use browser (click/type/select/press on any element), worker, planner, team runner |
| `scripts/replay_verify.py`, `scripts/team_verify.py` | differential replay verification (build under test vs bug-free build, X/Y blinded) |
| `scripts/claim_judge.py` | LLM judge of bug claims against the planted-bug catalog |

## Quick start (CPU only)

```bash
make bootstrap          # Python 3.11 venv from requirements.lock, Playwright Chromium, frontend build
make test               # unit + integration + orchestration + statistical (~140 tests)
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
