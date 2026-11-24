# Results and conclusions (2026-11-24)

**One-line verdict:** the system works end to end. On real Chromium on Namespace Devboxes, with
unseen bug templates, the trained DQN did **not** beat the fixed heuristic checklist or the
coverage-guided baseline, and was statistically indistinguishable from random-valid.
This is a measured negative result for the learning component, not for the infrastructure.

All numbers below come from files under `artifacts/runs/` (paths given). Prediction window for
every episode: *using the public UI state of a freshly seeded TaskFlow at episode start, a policy
gets 35 actions starting at reset*.

## 1. Primary result: sealed split, real browser, 2 Namespace Devboxes (LIVE)

Run `20261124T040828Z_devbox-sealed-live_fe011a`:
- 2 ephemeral Linux Devboxes (size S, `builtin:default`), both COMPLETED and expired.
- 40 pre-registered scenarios × 4 policies = 160 paired real-browser episodes, plus 18.3 Devbox-minutes.
- 577 s wall clock; 98 ms mean action latency.
- Templates B14–B20 were never trained on or used for model selection.
- DQN = frozen `dqn_s222`, sha256 `275719c4…648d`.

| policy | verified defects / 100 actions | recall (detectable) | FP rate | unmapped verified | actions → 1st defect |
|---|---|---|---|---|---|
| heuristic | **6.71** | 0.85 (94/110) | 0 | 0 | 11.3 |
| coverage | 4.86 | 0.62 (68/110) | 0 | 1* | 9.8 |
| **dqn** | 4.07 | 0.52 (57/110) | 0 | 0 | 13.1 |
| random | 4.00 | 0.51 (56/110) | 0 | 0 | 10.4 |

Paired bootstrap over scenarios (2,000 resamples, 95% CI, Δ = DQN − baseline):
- vs heuristic: Δ −2.64 [−3.36, −1.93], **heuristic better** (W/L/T 0/25/15)
- vs coverage: Δ −0.79 [−1.50, −0.14], **coverage better**
- vs random: Δ +0.07 [−0.64, +0.79], **inconclusive**

Strata (recall):

| | shared family, unseen template (B17, B18, B20) | new family (B14, B15, B16, B19) |
|---|---|---|
| heuristic | 32/48 | 62/62 |
| dqn | 10/48 | 47/62 |
| coverage | 7/48 | 61/62 |
| random | 3/48 | 53/62 |

DQN's only per-template win is B17 (blank title on edit: 6/10 vs ≤2/10), which fits its learned
habit of repeated title edits. Its worst gaps are B20 (duplicate→delete, 3/23 vs 23/23) and B16
(Escape, 7/14).

\* **Known oracle error in this run.** One coverage episode (sealed-036) produced a verified but
mis-named fingerprint, `undo.restore-fidelity.exists`. A B20 collateral delete removed a task that
an *earlier* undo had restored. It was fixed after the run (commit 141907b) and pinned as an exact
regression test (`tests/integration/test_live_regressions.py`). The recorded run is left unchanged.
The defect itself (B20) was real, so the 0.00 FP rate is correct; the finding is just named wrong.

## 2. Fast simulator, same sealed split (all 3 training seeds)
`artifacts/runs/final-sealed-fast-dqn_s{111,222,333}`. B14/B16 are excluded from the denominator
(not modelled in the simulator).

| | s111 | s222 | s333 | heuristic | coverage | random |
|---|---|---|---|---|---|---|
| defects/100 | 1.00 | 2.43 | 2.64 | 4.57 | 2.36 | 1.93 |
| vs heuristic (CI) | −3.57 [−4.21,−2.93] | −2.14 [−2.86,−1.50] | −1.93 [−2.43,−1.43] | | | |
| vs random (CI) | −0.93 [−1.50,−0.43] | +0.50 [−0.07,+1.07] | +0.71 [+0.14,+1.36] | | | |

Across seeds, DQN ranges from worse-than-random to slightly-better-than-random, and always loses to
the heuristic. Seed variance is large.

## 3. Validation (B11–B13) and seen templates (B01–B10), fast simulator
- Validation (`final-validation-fast-dqn_s*`): DQN 3.14 / 4.48 / 4.10; heuristic 4.48, coverage 3.81,
  random 3.14. The DQN numbers are **optimistically biased**: each checkpoint was selected on this
  same validation set (30 checkpoints per seed, baselines get one shot).
- Seen templates (train split, 60 new scenarios, obs v1 policy): DQN 4.62 vs heuristic/coverage
  5.91 (CI excludes 0), vs random 4.14 (inconclusive). DQN found its first defect fastest
  (6.9 actions vs ~13.5).

## 4. Diagnosis: why RL did not win
1. **The heuristic is a strong prior.** The checklist covers every action family once in ~23 steps,
   which matches how these defects are seeded (most need ≤4 actions).
2. **Policy collapse into a loop.** After its opening, the greedy DQN repeats
   `OPEN_NEXT → EDIT_TASK_TITLE → RELOAD` (validation: EDIT 329, OPEN_NEXT 309 of 1,050 actions), so it
   never reaches multi-step workflows like duplicate→delete (B20) or the 5-step filter cycle (B05).
3. **Reward sparsity and transfer.** Unseen templates reward different actions (duplicate, export)
   than the training pool. DQN learns what paid off in training, not a general exploration strategy.
4. **Not reward hacking.** Top-reward training episodes are 97% bug reward (32 of ~33). Shaping
   contributes ≤1.4, and the no-shaping ablation reaches the same top episodes
   (best validation 2.95 vs 3.14 shaped, seed 111).

Plausible next steps (not done): a recurrent or action-history-richer policy, entropy and
diversity at evaluation, PPO, a training pool with more workflow diversity, or curriculum learning.
Each needs a **fresh** sealed partition, because this one is now spent.

## 5. Engineering outcomes (verified)
- 20 bug templates across 13 families and 3 severities. Each has a red/green witness: fast via
  `make reachability`; B14/B16 in Chromium via `tests/browser/test_reachability_browser.py`.
- 0 false positives: 120+150 clean random episodes, plus every clean control scenario in the
  sealed and validation runs.
- Parity, 100 sequences (2,500 steps): 0 state, observation or domain-fingerprint mismatches.
  The only differences are the documented browser-only fingerprints.
- CPU training: 150k steps in ~125 s, peak RSS 272 MB, `cuda_available: false`.
- Devbox hygiene: 4 Devboxes were created across Phase 0, the live evaluation and the demo; all
  were expired, and `devbox list` shows no `bugscout-*` boxes.
