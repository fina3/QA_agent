# BugScout evaluation report — `sampler-sealed2-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| dqn | 40 | 2.571 | 0.4 (36/90) | 0.0 | 0 | 4.47 | 0.998 | 0 |
| dqn@0.1 | 40 | 2.571 | 0.4 (36/90) | 0.0 | 0 | 4.92 | 1.0 | 0 |
| heuristic | 40 | 3.786 | 0.589 (53/90) | 0.0 | 0 | 16.77 | 1.0 | 0 |
| hybrid | 40 | 3.857 | 0.6 (54/90) | 0.0 | 0 | 17.09 | 1.0 | 0 |
| ppo | 40 | 2.0 | 0.311 (28/90) | 0.0 | 0 | 11.79 | 1.0 | 0 |
| ppo@1 | 40 | 2.5 | 0.389 (35/90) | 0.0 | 0 | 14.77 | 1.0 | 0 |
| random | 40 | 2.143 | 0.333 (30/90) | 0.0 | 0 | 9.1 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_dqn@0.1**: Δ defects/100 = 0.0 CI [-0.286, 0.286] — inconclusive (pre-registered, n=40; W/L/T 2/2/36)
- **dqn_vs_heuristic**: Δ defects/100 = -1.214 CI [-1.786, -0.643] — B better (pre-registered, n=40; W/L/T 1/15/24)
- **dqn_vs_ppo@1**: Δ defects/100 = 0.071 CI [-0.5, 0.643] — inconclusive (pre-registered, n=40; W/L/T 7/7/26)
- **dqn_vs_ppo**: Δ defects/100 = 0.571 CI [0.0, 1.143] — inconclusive (pre-registered, n=40; W/L/T 13/5/22)
- **dqn_vs_hybrid**: Δ defects/100 = -1.286 CI [-1.929, -0.714] — B better (pre-registered, n=40; W/L/T 1/16/23)
- **dqn_vs_random**: Δ defects/100 = 0.429 CI [-0.143, 1.0] — inconclusive (pre-registered, n=40; W/L/T 9/3/28)
- **dqn@0.1_vs_dqn**: Δ defects/100 = 0.0 CI [-0.286, 0.286] — inconclusive (pre-registered, n=40; W/L/T 2/2/36)
- **ppo@1_vs_ppo**: Δ defects/100 = 0.5 CI [-0.143, 1.214] — inconclusive (pre-registered, n=40; W/L/T 11/6/23)
- **dqn@0.1_vs_random**: Δ defects/100 = 0.429 CI [-0.143, 1.0] — inconclusive (pre-registered, n=40; W/L/T 9/3/28)
- **dqn@0.1_vs_heuristic**: Δ defects/100 = -1.214 CI [-1.786, -0.643] — B better (pre-registered, n=40; W/L/T 1/15/24)
- **dqn@0.1_vs_hybrid**: Δ defects/100 = -1.286 CI [-1.857, -0.714] — B better (pre-registered, n=40; W/L/T 1/16/23)
- **ppo@1_vs_random**: Δ defects/100 = 0.357 CI [-0.286, 1.0] — inconclusive (pre-registered, n=40; W/L/T 10/5/25)
- **ppo@1_vs_heuristic**: Δ defects/100 = -1.286 CI [-2.071, -0.5] — B better (pre-registered, n=40; W/L/T 4/16/20)
- **ppo@1_vs_hybrid**: Δ defects/100 = -1.357 CI [-2.143, -0.571] — B better (pre-registered, n=40; W/L/T 4/17/19)

## Per-template recall

| template | dqn | dqn@0.1 | heuristic | hybrid | ppo | ppo@1 | random |
|---|---|---|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 | 1/11 | 0/11 |
| B22 | 13/17 | 13/17 | 12/17 | 13/17 | 10/17 | 9/17 | 2/17 |
| B23 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| B24 | 0/13 | 0/13 | 0/13 | 0/13 | 4/13 | 0/13 | 1/13 |
| B25 | 0/14 | 0/14 | 14/14 | 14/14 | 0/14 | 4/14 | 4/14 |
| B26 | 12/12 | 12/12 | 12/12 | 12/12 | 4/12 | 10/12 | 12/12 |
| B27 | 1/13 | 1/13 | 5/13 | 5/13 | 0/13 | 1/13 | 1/13 |

## Reproducibility

```json
{
  "run_id": "sampler-sealed2-fast",
  "started_at": "2026-11-26T06:56:53.173529+00:00",
  "git_sha": "0aef0b80bd7d7495f38e9800ec8309449b6a247d",
  "split": "sealed2",
  "split_manifest_sha256": "c20424ae25dac8886b27ffecb98faf9b52ecbdcfb0aeed667fdb69cf03acf403",
  "bug_catalog_sha256": "1f4fe66e156e91c6e071c6db2dc0dd3cd26147670c06d7583c568e5fbbd2893e",
  "checkpoint": null,
  "checkpoint_sha256": null,
  "executor": "fast",
  "provider": "local",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": null
}
```
