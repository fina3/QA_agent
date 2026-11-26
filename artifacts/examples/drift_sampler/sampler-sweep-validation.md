# BugScout evaluation report — `sampler-sweep-validation`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **validation** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| dqn | 30 | 4.476 | 0.87 (47/54) | 0.0 | 0 | 8.83 | 1.0 | 0 |
| dqn@0.1 | 30 | 4.762 | 0.926 (50/54) | 0.0 | 0 | 9.6 | 1.0 | 0 |
| dqn@0.25 | 30 | 4.286 | 0.833 (45/54) | 0.0 | 0 | 10.16 | 1.0 | 0 |
| dqn@0.5 | 30 | 4.095 | 0.796 (43/54) | 0.0 | 0 | 10.02 | 1.0 | 0 |
| dqn@1 | 30 | 4.286 | 0.833 (45/54) | 0.0 | 0 | 12.64 | 1.0 | 0 |
| dqn@2 | 30 | 3.619 | 0.704 (38/54) | 0.0 | 0 | 16.71 | 1.0 | 0 |
| heuristic | 30 | 4.476 | 0.87 (47/54) | 0.0 | 0 | 12.81 | 1.0 | 0 |
| ppo | 30 | 3.81 | 0.741 (40/54) | 0.0 | 0 | 16.43 | 1.0 | 0 |
| ppo@0.1 | 30 | 3.714 | 0.722 (39/54) | 0.0 | 0 | 16.15 | 1.0 | 0 |
| ppo@0.25 | 30 | 3.81 | 0.741 (40/54) | 0.0 | 0 | 15.07 | 1.0 | 0 |
| ppo@0.5 | 30 | 4.0 | 0.778 (42/54) | 0.0 | 0 | 15.83 | 1.0 | 0 |
| ppo@1 | 30 | 4.19 | 0.815 (44/54) | 0.0 | 0 | 17.55 | 1.0 | 0 |
| ppo@2 | 30 | 3.238 | 0.63 (34/54) | 0.0 | 0 | 15.47 | 1.0 | 0 |
| random | 30 | 3.143 | 0.611 (33/54) | 0.0 | 0 | 16.09 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_random**: Δ defects/100 = 1.333 CI [0.381, 2.286] — A better (pre-registered, n=30; W/L/T 13/3/14)
- **dqn_vs_ppo@0.1**: Δ defects/100 = 0.762 CI [0.095, 1.429] — A better (pre-registered, n=30; W/L/T 11/3/16)
- **dqn_vs_ppo@0.25**: Δ defects/100 = 0.667 CI [-0.095, 1.333] — inconclusive (pre-registered, n=30; W/L/T 11/3/16)
- **dqn_vs_ppo@1**: Δ defects/100 = 0.286 CI [-0.571, 1.143] — inconclusive (pre-registered, n=30; W/L/T 8/4/18)
- **dqn_vs_dqn@0.1**: Δ defects/100 = -0.286 CI [-0.952, 0.286] — inconclusive (pre-registered, n=30; W/L/T 2/3/25)
- **dqn_vs_dqn@1**: Δ defects/100 = 0.19 CI [-0.571, 0.952] — inconclusive (pre-registered, n=30; W/L/T 8/4/18)
- **dqn_vs_dqn@0.5**: Δ defects/100 = 0.381 CI [-0.286, 1.048] — inconclusive (pre-registered, n=30; W/L/T 8/3/19)
- **dqn_vs_ppo**: Δ defects/100 = 0.667 CI [0.0, 1.238] — inconclusive (pre-registered, n=30; W/L/T 10/3/17)
- **dqn_vs_ppo@2**: Δ defects/100 = 1.238 CI [0.381, 2.095] — A better (pre-registered, n=30; W/L/T 11/2/17)
- **dqn_vs_ppo@0.5**: Δ defects/100 = 0.476 CI [-0.19, 1.143] — inconclusive (pre-registered, n=30; W/L/T 7/3/20)
- **dqn_vs_dqn@2**: Δ defects/100 = 0.857 CI [0.19, 1.524] — A better (pre-registered, n=30; W/L/T 9/2/19)
- **dqn_vs_dqn@0.25**: Δ defects/100 = 0.19 CI [-0.476, 0.857] — inconclusive (pre-registered, n=30; W/L/T 4/2/24)
- **dqn_vs_heuristic**: Δ defects/100 = 0.0 CI [-0.762, 0.667] — inconclusive (pre-registered, n=30; W/L/T 5/3/22)

## Per-template recall

| template | dqn | dqn@0.1 | dqn@0.25 | dqn@0.5 | dqn@1 | dqn@2 | heuristic | ppo | ppo@0.1 | ppo@0.25 | ppo@0.5 | ppo@1 | ppo@2 | random |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B11 | 19/22 | 22/22 | 21/22 | 21/22 | 19/22 | 13/22 | 22/22 | 21/22 | 22/22 | 20/22 | 19/22 | 20/22 | 15/22 | 14/22 |
| B12 | 17/17 | 17/17 | 14/17 | 16/17 | 17/17 | 17/17 | 17/17 | 17/17 | 17/17 | 17/17 | 17/17 | 16/17 | 15/17 | 16/17 |
| B13 | 11/15 | 11/15 | 10/15 | 6/15 | 9/15 | 8/15 | 8/15 | 2/15 | 0/15 | 3/15 | 6/15 | 8/15 | 4/15 | 3/15 |

## Reproducibility

```json
{
  "run_id": "sampler-sweep-validation",
  "started_at": "2026-11-26T06:56:20.522191+00:00",
  "git_sha": "f25d343d49df6643ec320e94a44fdb347ea4e47b",
  "split": "validation",
  "split_manifest_sha256": "d334d77ea4f5e28d96b8c8c522395aa0aa37d73a65df4dd10218aad68afd2b02",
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
