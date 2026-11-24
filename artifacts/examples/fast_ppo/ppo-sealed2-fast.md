# BugScout evaluation report — `ppo-sealed2-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| dqn | 40 | 2.571 | 0.4 (36/90) | 0.0 | 0 | 4.47 | 0.998 | 0 |
| heuristic | 40 | 3.786 | 0.589 (53/90) | 0.0 | 0 | 16.77 | 1.0 | 0 |
| hybrid | 40 | 3.857 | 0.6 (54/90) | 0.0 | 0 | 17.09 | 1.0 | 0 |
| ppo | 40 | 2.0 | 0.311 (28/90) | 0.0 | 0 | 11.79 | 1.0 | 0 |
| random | 40 | 2.143 | 0.333 (30/90) | 0.0 | 0 | 9.1 | 1.0 | 0 |
| rppo | 40 | 1.643 | 0.256 (23/90) | 0.0 | 0 | 7.74 | 0.996 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_ppo**: Δ defects/100 = 0.571 CI [0.0, 1.143] — inconclusive (pre-registered, n=40; W/L/T 13/5/22)
- **dqn_vs_heuristic**: Δ defects/100 = -1.214 CI [-1.786, -0.643] — B better (pre-registered, n=40; W/L/T 1/15/24)
- **dqn_vs_rppo**: Δ defects/100 = 0.929 CI [0.429, 1.429] — A better (pre-registered, n=40; W/L/T 13/1/26)
- **dqn_vs_hybrid**: Δ defects/100 = -1.286 CI [-1.929, -0.714] — B better (pre-registered, n=40; W/L/T 1/16/23)
- **dqn_vs_random**: Δ defects/100 = 0.429 CI [-0.143, 1.0] — inconclusive (pre-registered, n=40; W/L/T 9/3/28)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.071 CI [0.0, 0.214] — inconclusive (pre-registered, n=40; W/L/T 1/0/39)

## Per-template recall

| template | dqn | heuristic | hybrid | ppo | random | rppo |
|---|---|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 |
| B22 | 13/17 | 12/17 | 13/17 | 10/17 | 2/17 | 0/17 |
| B23 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| B24 | 0/13 | 0/13 | 0/13 | 4/13 | 1/13 | 0/13 |
| B25 | 0/14 | 14/14 | 14/14 | 0/14 | 4/14 | 1/14 |
| B26 | 12/12 | 12/12 | 12/12 | 4/12 | 12/12 | 12/12 |
| B27 | 1/13 | 5/13 | 5/13 | 0/13 | 1/13 | 0/13 |

## Strata (recall)

- dqn: single_step 22/22; multi_step 14/68
- heuristic: single_step 22/22; multi_step 31/68
- hybrid: single_step 22/22; multi_step 32/68
- ppo: single_step 14/22; multi_step 14/68
- random: single_step 22/22; multi_step 8/68
- rppo: single_step 22/22; multi_step 1/68

## Reproducibility

```json
{
  "run_id": "ppo-sealed2-fast",
  "started_at": "2026-11-24T18:06:27.513576+00:00",
  "git_sha": "69d6d632ed279421f2e9a7dbd92bf8bedbc4a56c-dirty",
  "split": "sealed2",
  "split_manifest_sha256": "c20424ae25dac8886b27ffecb98faf9b52ecbdcfb0aeed667fdb69cf03acf403",
  "bug_catalog_sha256": "1f4fe66e156e91c6e071c6db2dc0dd3cd26147670c06d7583c568e5fbbd2893e",
  "checkpoint": "artifacts/models/dqn_s222.zip",
  "checkpoint_sha256": "275719c48aa4374f2500aba6cbbd24442051c9b2d0135138b14829711011648d",
  "executor": "fast",
  "provider": "local",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": null
}
```
