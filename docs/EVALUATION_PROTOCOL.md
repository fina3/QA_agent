# Evaluation protocol

## Pre-registration (all committed before any sealed evaluation)
| item | file | sha256 / commit |
|---|---|---|
| validation manifest (30 ep, B11–B13, 3 clean) | `configs/splits/validation.yaml` | `d334d77e…2b02` (b288f78) |
| sealed manifest (40 ep, B14–B20, 4 clean) | `configs/splits/sealed_eval.yaml` | `c63b50b3…0b92` (b288f78) |
| frozen DQN candidates + selection rule | `configs/frozen_candidates.yaml` | e3a8e2d |
| policies, budgets, seeds | `configs/eval.yaml` | 35 actions/episode; order_seed 2026; baseline_seed 7; 2,000 bootstrap resamples |

## Procedure
- Four policies use the same API, the same scenarios (paired) and the same 35-action budget:
  `random`, `heuristic`, `coverage`, `dqn` (greedy).
- The per-scenario execution order is shuffled (`order_seed`), so infrastructure drift does not line
  up with one method.
- Primary outcome: `100 · Σ unique verified root causes / Σ actions` (all budgeted actions,
  including invalid no-ops).
- Secondary outcomes: recall over detectable injected templates (the denominator excludes
  browser-only templates in the fast adapter); false-positive rate = unverified reports / reports;
  unmapped verified findings; actions to first defect; workflows covered; latency;
  Devbox-minutes.
- Uncertainty: paired bootstrap over scenarios. Verdict "A better" / "B better" when the 95% CI
  excludes 0. Labelled exploratory if n < 30.
- Strata (sealed): shared-family unseen templates {B17, B18, B20} vs new families {B14, B15, B16, B19}.
- Retries: a transiently failed worker job is retried at most once, with an idempotency key
  `run_id/worker/attempt`. Only one attempt's bundle is merged, so retries never add episodes.
- Reported separately: `fast_validation`, `fast_sealed` (simulator) and `browser_sealed` (Namespace,
  the only results that support real-GUI claims).

## Selection-bias note
DQN checkpoints were chosen on validation (30 per seed); baselines have nothing to tune. Validation
numbers are therefore optimistic for DQN. The sealed split is the unbiased comparison.

## Contamination log
- Obs schema v1 → v2 after validation results (before any sealed run). v1 runs are kept but superseded.
- The sealed split has now been used. Any redesign needs a fresh sealed partition
  (`suite generate --split sealed --force` with a new seed and new templates), and this partition
  should be marked contaminated.
- Fresh partition `sealed2` (`configs/splits/sealed_v2.yaml`, 40 ep, B21–B28, 4 clean, generator
  seed 4242; catalog `bugcatalog-v2`). Templates were written by an author independent of policy
  design; like `sealed`, it fails closed unless the evaluator unseals it. Strata: single-step vs
  multi-step witnesses (`STRATA_SEALED2` in `bugscout/cli.py`). Never use it for training,
  tuning or model selection; evaluate with `--split sealed2` once policies are frozen.
- v2 (2026-11-24): `explore`/`hybrid` were frozen at `4ea4f80` before `sealed2` (B21–B28, independent
  author, `c20424ae…f403`) was merged. Primary hypothesis: hybrid > heuristic. `sealed2` has now been
  used too (live run `20261124T070058Z_devbox-sealed2-live_d8ca5c`). The old `sealed` split was
  rerun with the v2 policies in the fast adapter for reference only (contaminated).
- Fresh partition `sealed3` (`configs/splits/sealed_v3.yaml`, 40 ep, B29–B36, 2–4 templates per
  bug episode, 4 clean, generator seed 7331; catalog `bugcatalog-v3`). Templates were written by an
  author independent of policy design, who did not read the policy or LLM-tester code; template
  details live only in the trusted catalog. Like `sealed`/`sealed2` it fails closed unless the
  evaluator unseals it. Strata: single-step vs multi-step witnesses (`STRATA_SEALED3` in
  `bugscout/cli.py`). Unused as of creation: never use it for training, tuning or model
  selection; evaluate with `--split sealed3` only once policies are frozen.
- 2026-11-30: `sealed3` was used once, for the pre-registered evaluation in `configs/sealed3_plan.yaml`
  (run `sealed3-llm-v3`, RESULTS §0d). It is now contaminated too, so a new claim needs a `sealed4`.
- Fresh partition `sealed4` (`configs/splits/sealed_v4.yaml`, 40 ep, B37–B44, 2–4 templates per
  bug episode, 4 clean, generator seed 8191; catalog `bugcatalog-v4`). Templates were written by an
  author independent of policy design, who did not read the policy, LLM-tester or observer code, the
  run/claim scripts or RESULTS; template details live only in the trusted catalog. Like the earlier
  sealed splits it fails closed unless the evaluator unseals it. Strata: single-step vs multi-step
  witnesses (`STRATA_SEALED4` in `bugscout/cli.py`). The oracle gained general contract checks with
  this partition; a frozen pre-sealed4 oracle can be run alongside for comparison. Unused as of
  creation: never use it for training, tuning or model selection; evaluate with `--split sealed4`
  only once policies are frozen.
- 2026-12-04: `sealed4` was used once (configs/sealed4_plan.yaml, run `sealed4-qa4`, RESULTS §0e), so it is now
  contaminated. The LLM CLI saw recent git commit titles; future LLM runs must start outside the repo.
- Fresh partition `sealed5` (`configs/splits/sealed_v5.yaml`, 40 ep, B45–B52, 1–3 templates per
  bug episode, 4 clean, generator seed 6143; catalog `bugcatalog-v5`). Templates were written by an
  author independent of policy design, who did not read the policy, LLM-tester or observer code, the
  run/claim scripts or RESULTS; template details live only in the trusted catalog. Like the earlier
  sealed splits it fails closed unless the evaluator unseals it. Strata: single-step vs multi-step
  witnesses (`STRATA_SEALED5` in `bugscout/cli.py`). The oracle gained general contract checks with
  this partition; the frozen pre-sealed4 oracle can still be run alongside for comparison. Unused as of
  creation: never use it for training, tuning or model selection; evaluate with `--split sealed5`
  only once policies are frozen.
- 2026-12-04 (found while building the team study): in `scripts/replay_verify.py` the replay
  screenshots were named `<scenario>_sut_afterNN.png` / `<scenario>_ref_afterNN.png`, and the
  verifier prompt gave those paths. The X/Y labels were blinded but the file names told the verifier
  which build was under test. This affects the diff-verified numbers of sealed3 (§0d) and sealed4
  (§0e, conditions B and D); the size of the effect is unknown. Fixed in 658b914 (neutral random
  names, mapping kept only in `verify*/shot_names.json`). The same commit makes every LLM call run
  outside any git tree (no commit titles in context) and kills hung calls with their process group.
- 2026-12-05: `sealed5` was used once (configs/team_plan.yaml, run `sealed5-team`, RESULTS §0f), so it is now
  contaminated. A new claim needs a fresh blind `sealed6`.
- 2026-12-06: sealed4 diff-verification re-run with neutral screenshot names (`scripts/reverify_sealed4.sh`):
  B 23 → 24 verified bugs, D 40 → 40, none lost. The file-name leak had no material effect on §0e.
