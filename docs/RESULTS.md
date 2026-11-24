# Results and conclusions (2026-11-24)

> **Update (v2, section 0):** a checklist + state-graph exploration hybrid beat the checklist on a
> fresh, independently authored held-out set in real Chromium: +0.36 defects/100 actions,
> 95% CI [+0.07, +0.71]. The DQN finding below still stands.

**One-line verdict:** the system works end to end. On real Chromium on Namespace Devboxes, with
unseen bug templates, the trained DQN did **not** beat the fixed heuristic checklist or the
coverage-guided baseline, and was statistically indistinguishable from random-valid.
This is a measured negative result for the learning component, not for the infrastructure.

All numbers below come from files under `artifacts/runs/` (paths given). Prediction window for
every episode: *using the public UI state of a freshly seeded TaskFlow at episode start, a policy
gets 35 actions starting at reset*.

## 0. Follow-up (v2): search-based policies on a fresh held-out set

After the negative DQN result, two non-learning policies were added (`bugscout/rl/policies.py`):
- `explore`: online state-graph exploration (GUI fuzzing) over the public observation. Untried
  (screen, action) edges come first, then untried action pairs/triples; edges that changed nothing
  are penalised.
- `hybrid`: one pass of the heuristic checklist, then `explore` for the rest of the budget.

**Protocol.** The policies were tuned on train/validation only, then frozen and committed
(`4ea4f80`, `configs/frozen_policies_v2.yaml`). The primary hypothesis was also fixed then:
*hybrid > heuristic*. Eight new templates (B21–B28) and the split `sealed2` (40 scenarios, seed 4242,
sha256 `c20424ae…f403`) were written by a separate agent in its own git worktree and merged
afterwards (`6e8ee1f`). The policy author had not seen them before the policies were frozen.

**Live result** (`20261124T070058Z_devbox-sealed2-live_d8ca5c`; real Chromium on 2 Devboxes;
240 episodes; 35.1 Devbox-minutes; 0 harness errors; 0 false positives; 0 unmapped):

| policy | defects / 100 actions | recall of injected bugs | multi-step bugs found |
|---|---|---|---|
| **hybrid** | **4.14** | 0.54 | 36/85 |
| heuristic | 3.79 | 0.50 | 31/85 |
| coverage | 3.71 | 0.49 | 30/85 |
| explore | 3.43 | 0.45 | 26/85 |
| random | 2.86 | 0.37 | 18/85 |
| dqn (s222) | 2.64 | 0.35 | 15/85 |

**Paired bootstrap, 95% CI:**
- **hybrid vs heuristic (primary): +0.36 [+0.07, +0.71]. Hybrid is better.** It won 5 scenarios,
  lost 0 and tied 35. The effect is real but small.
- explore vs random: +0.57 [0.00, +1.21], borderline. Explore vs coverage: −0.29 [−1.07, +0.50],
  inconclusive. Explore vs heuristic: −0.36 [−1.21, +0.43], inconclusive.
- DQN loses to hybrid, heuristic and coverage, and is inconclusive vs random. This confirms
  section 1 on a new set.

**Fast simulator, same split** (`artifacts/examples/fast_v2/v2-sealed2-fast.md`): hybrid 3.86 vs
heuristic 3.79, +0.07 [0.00, +0.21], inconclusive. The browser run separated them more because the
browser-only template rewarded the exploration phase.

**Per template (live).** B23 and B26 were found by every policy. B21 was found by none, and B24
by at most 1 in 13 episodes. So two of the eight new bugs are effectively out of reach for all
current policies. B28 shows the value of exploration most clearly: the checklist never found it
(0/17), random found it 11/17, coverage 14/17 and hybrid 4/17. The hybrid's explore phase gets only
about 12 actions, which is too few to reach B28 reliably.

**Conclusion.** Checklist + exploration is the best policy measured. It is significantly but only
modestly better than the checklist. Exploration alone is about as good as coverage-guided, not
better. The clearest headroom is budget allocation: a checklist that is shorter or interleaved with
exploration should recover much of B28 without losing what the checklist finds. That would need
a fresh sealed split to test, because `sealed2` is now used.

Other changes merged with sealed2: the new author's 2,000+-episode sweeps found oracle
attribution mistakes, including one in B10 (the wrong fingerprint was recorded when an undone task
was seen only at a later step). These were fixed. The v1 numbers in section 1 were produced before
that fix and are left as recorded.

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
