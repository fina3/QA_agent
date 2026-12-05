# Architecture

```
            bugscout.cli  (seeds, manifests, run ids, make targets)
                 |  train / evaluate / dispatch
   +-------------+-------------------------------+
   | CPU RL learner (bugscout.rl)                | Namespace Devbox workers (orchestration.worker)
   |  SB3 DQN, MLP 64x64, replay buffer          |  TaskFlow on 127.0.0.1 + Chromium (Playwright)
   |  obs: 67 public features  act: Discrete(18) |  BrowserActionExecutor, traces/screenshots
   +-------------+-------------------------------+
                 |                                     |
   Fast adapter (executors.fast)          Independent oracle (bugscout.oracle)
    same backend code, :memory: SQLite     reference contract model, probes, replay confirm
    Python port of the React client        trusted controller installs sealed mutations
                 \                                     /
                  telemetry (JSONL) -> report / dashboard
```

## Trust boundaries
- **Policy** (`bugscout.rl.policies`) receives `obs: float32[67]` and a public validity mask. Nothing else.
- **Env** (`bugscout.rl.env`) builds observations from `PublicUIState` only. Oracle results enter the
  scalar reward and the `info` dict (for loggers), never the observation.
- **Harness/oracle** (`bugscout.harness`, `bugscout.oracle`) is trusted. It sees public observations,
  read-only API probes and trusted DB snapshots, but never the bug IDs.
- **Trusted controller** (`InProcessController`, `HttpController`) is the only code that unseals
  `SealedBugs` and installs knobs (`app.backend.mutation_engine`).
- **Scoring** (`bugscout.telemetry.scoring`) maps fingerprints to templates *after* each episode.

## TaskFlow contract (implemented by the app, re-implemented by the oracle)
- Titles are trimmed; 1–200 characters after trimming, else 422. Status ∈ {BACKLOG, IN_PROGRESS,
  BLOCKED, DONE}; priority ∈ {LOW, MEDIUM, HIGH}; dates are ISO.
- List: live tasks of the project. `q`: trimmed, case-insensitive title substring. `status`: exact,
  where `ALL`/empty means everything. Sorted by priority (HIGH>MEDIUM>LOW), then id. Column badges
  count all live tasks of the project per status, independent of the active search and filter.
- Duplicate copies every field's current value (new id). Delete soft-deletes exactly the confirmed id
  and pushes it on the undo stack. Undo pops the stack (last deleted first) and restores that task
  unchanged. Bulk sets the status, and nothing else, on every selected id. A single-task edit changes
  only the fields that were submitted.
- CSV export: RFC 4180, header + one row per live task of the project ordered by id, tags joined by `;`.
- Client: every action first dismisses the toast. Create/duplicate/delete/undo/bulk/search/filter
  refetch; single-task edits apply the response optimistically (in place, or moved to the bottom of
  the new column if status changed). Edit drafts persist after a rejected save. A reload resets
  search/filter/undo availability. The Board button shows the whole board (no search, no filter).
  Escape closes dialogs and changes nothing else.

## Episode flow
1. `env.reset(scenario)`: the controller seeds a new DB from `(scenario_id, data_seed)` and installs
   the sealed knobs; the executor opens a fresh page or context; the oracle snapshots the initial state.
2. `env.step(a)`: check validity on the public state. If valid, resolve params from
   `(episode_seed, step, public state)`, execute through the UI, observe, run the oracle check, then
   confirm new fingerprints (replay in a fresh instance; deferred to episode end for the browser).
3. Reward = 8·new verified unique fingerprints + 0.05·new workflow + 0.01·new (bucket, action)
   − 0.02 − 0.2·invalid − 0.1·(no-op streak ≥ 3). Truncated at 35 actions or 120 s.

## Bug catalog (52 templates; `configs/bug_catalog.yaml`)
- Train: B01–B10 (validation, search, filtering, sorting, state-transition, deletion, undo).
- Validation: B11–B13 (data-fidelity, date, export).
- Sealed: B14–B16 (UI rendering, notification, keyboard), plus B17–B20 added before final
  evaluation: shared-family unseen templates (B17 validation, B18 state-transition, B20 deletion)
  and a new family (B19 aggregation).
- Browser-only: B14 (DOM geometry), B16 (Escape key).
- Sealed2: B21–B28, a second held-out set (`configs/splits/sealed_v2.yaml`) authored independently
  of policy design after the first sealed split was used. Its contents are trusted/evaluator-only.
- Sealed3: B29–B36, a third held-out set (`configs/splits/sealed_v3.yaml`) authored independently
  of policy design after sealed2 was used. Its contents are trusted/evaluator-only.
- Sealed4: B37–B44, a fourth held-out set (`configs/splits/sealed_v4.yaml`) authored independently
  of policy design after sealed3 was used. Its contents are trusted/evaluator-only.
- Sealed5: B45–B52, a fifth held-out set (`configs/splits/sealed_v5.yaml`) authored independently
  of policy design after sealed4 was used. Its contents are trusted/evaluator-only.
