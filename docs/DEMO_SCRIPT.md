# Demo script (6–8 min)

Prep (5 min before): `devbox login`; `make dashboard` → http://127.0.0.1:8050; check that
`devbox list` shows no stale `bugscout-*` boxes. Keep `artifacts/examples/backup_replay/*.webm` open
in a tab as the **labelled replay** fallback.

1. **Opening (20 s).** "BugScout uses reinforcement learning, not a prompt, to learn which GUI
   workflows find defects. Training runs on CPUs. Namespace Devboxes give isolated real computers for
   evaluation."
2. **TaskFlow (45 s).** Show `artifacts/examples/taskflow_board.png` or `make demo --headed`:
   board, filters, edit dialog, bulk bar. "20 controlled defects are injected; the agent is never
   told which ones."
3. **Learning loop (60 s).** In the dashboard, pick the `train-s222` run: training curves, epsilon
   schedule, validation. Loop: public UI features → DQN picks 1 of 18 actions → Playwright
   clicks/types → independent oracle verifies → reward.
4. **Launch Devboxes (45 s).**
   `ALLOW_NAMESPACE_BILLING=1 bugscout demo --provider namespace --live --split sealed --scenario-index 35`
   Show the created `bugscout-demo-*` name, the bootstrap line (`torch 2.5.1+cpu`,
   `cuda_available: false`, Chromium 131), and the TTL.
5. **Live episode (60–90 s).** The dashboard's *Live worker activity* panel shows LIVE frames, the
   last action and the public observation. If the panel says "LAST SESSION · NOT LIVE", say so and
   play the replay video.
6. **Investigate a defect (60 s).** Bug feed: `layout.card-title-overflow` (browser-only),
   `keyboard.escape-closes-dialog`, `aggregate.column-count`, each with expected/actual, screenshot
   and `npx playwright show-trace …`, verified by replay from a reset.
7. **Compare policies (60–90 s).** Select the LIVE sealed run: DQN 4.07 vs heuristic 6.71 /
   coverage 4.86 / random 4.00. Forest plot: **heuristic and coverage are significantly better;
   DQN vs random is inconclusive.** Say it plainly; then cover the diagnosis (policy collapse into
   an edit loop; misses multi-step workflows).
8. **Closing (20 s).** "Namespace is the fleet execution layer; the CPU agent is a learned QA
   strategy. The pipeline is reusable, and this measurement tells us the learned strategy isn't
   good enough yet."

Disclosure for step 5: scenario sealed-026 was chosen because DQN did well on it in the evaluation run.
