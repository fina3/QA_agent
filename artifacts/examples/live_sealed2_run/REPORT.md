# BugScout evaluation report — `20261124T070058Z_devbox-sealed2-live_d8ca5c`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| coverage | 40 | 3.714 | 0.486 (52/107) | 0.0 | 0 | 14.33 | 1.0 | 0 |
| dqn | 40 | 2.643 | 0.346 (37/107) | 0.0 | 0 | 5.22 | 0.998 | 0 |
| explore | 40 | 3.429 | 0.449 (48/107) | 0.0 | 0 | 12.71 | 1.0 | 0 |
| heuristic | 40 | 3.786 | 0.495 (53/107) | 0.0 | 0 | 16.77 | 1.0 | 0 |
| hybrid | 40 | 4.143 | 0.542 (58/107) | 0.0 | 0 | 17.98 | 1.0 | 0 |
| random | 40 | 2.857 | 0.374 (40/107) | 0.0 | 0 | 11.62 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_hybrid**: Δ defects/100 = -1.5 CI [-2.214, -0.786] — B better (pre-registered, n=40; W/L/T 2/17/21)
- **dqn_vs_heuristic**: Δ defects/100 = -1.143 CI [-1.786, -0.571] — B better (pre-registered, n=40; W/L/T 2/15/23)
- **dqn_vs_explore**: Δ defects/100 = -0.786 CI [-1.571, 0.0] — inconclusive (pre-registered, n=40; W/L/T 7/14/19)
- **dqn_vs_coverage**: Δ defects/100 = -1.071 CI [-1.929, -0.286] — B better (pre-registered, n=40; W/L/T 6/17/17)
- **dqn_vs_random**: Δ defects/100 = -0.214 CI [-0.929, 0.5] — inconclusive (pre-registered, n=40; W/L/T 8/11/21)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.357 CI [0.071, 0.714] — A better (pre-registered, n=40; W/L/T 5/0/35)
- **explore_vs_random**: Δ defects/100 = 0.571 CI [0.0, 1.214] — inconclusive (pre-registered, n=40; W/L/T 12/5/23)
- **explore_vs_coverage**: Δ defects/100 = -0.286 CI [-1.071, 0.5] — inconclusive (pre-registered, n=40; W/L/T 8/10/22)
- **explore_vs_heuristic**: Δ defects/100 = -0.357 CI [-1.214, 0.429] — inconclusive (pre-registered, n=40; W/L/T 11/16/13)
- **hybrid_vs_explore**: Δ defects/100 = 0.714 CI [-0.214, 1.643] — inconclusive (pre-registered, n=40; W/L/T 18/11/11)

## Per-template recall

| template | coverage | dqn | explore | heuristic | hybrid | random |
|---|---|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 |
| B22 | 6/17 | 13/17 | 2/17 | 12/17 | 13/17 | 1/17 |
| B23 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| B24 | 1/13 | 0/13 | 1/13 | 0/13 | 0/13 | 1/13 |
| B25 | 8/14 | 0/14 | 11/14 | 14/14 | 14/14 | 4/14 |
| B26 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 |
| B27 | 1/13 | 1/13 | 2/13 | 5/13 | 5/13 | 1/13 |
| B28 | 14/17 | 1/17 | 10/17 | 0/17 | 4/17 | 11/17 |

## Strata (recall)

- coverage: single_step 22/22; multi_step 30/85
- dqn: single_step 22/22; multi_step 15/85
- explore: single_step 22/22; multi_step 26/85
- heuristic: single_step 22/22; multi_step 31/85
- hybrid: single_step 22/22; multi_step 36/85
- random: single_step 22/22; multi_step 18/85

## Reproducibility

```json
{
  "run_id": "20261124T070058Z_devbox-sealed2-live_d8ca5c",
  "started_at": "2026-11-24T07:00:59.094424+00:00",
  "git_sha": "85b10963a5e6c11a533e9d6b5f276647f5884909",
  "split": "sealed2",
  "split_manifest_sha256": "c20424ae25dac8886b27ffecb98faf9b52ecbdcfb0aeed667fdb69cf03acf403",
  "bug_catalog_sha256": "1f4fe66e156e91c6e071c6db2dc0dd3cd26147670c06d7583c568e5fbbd2893e",
  "checkpoint": "artifacts/models/dqn_s222.zip",
  "checkpoint_sha256": "275719c48aa4374f2500aba6cbbd24442051c9b2d0135138b14829711011648d",
  "executor": "browser",
  "provider": "namespace",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": "131.0.6778.33"
}
```
