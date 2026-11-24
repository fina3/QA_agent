# BugScout evaluation report — `dev2-validation-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **validation** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| coverage | 30 | 3.81 | 0.741 (40/54) | 0.0 | 0 | 15.9 | 1.0 | 0 |
| dqn | 30 | 4.476 | 0.87 (47/54) | 0.0 | 0 | 8.83 | 1.0 | 0 |
| explore | 30 | 4.095 | 0.796 (43/54) | 0.0 | 0 | 14.37 | 1.0 | 0 |
| heuristic | 30 | 4.476 | 0.87 (47/54) | 0.0 | 0 | 12.81 | 1.0 | 0 |
| hybrid | 30 | 4.857 | 0.944 (51/54) | 0.0 | 0 | 14.16 | 1.0 | 0 |
| random | 30 | 3.143 | 0.611 (33/54) | 0.0 | 0 | 16.09 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_hybrid**: Δ defects/100 = -0.381 CI [-1.048, 0.19] — inconclusive (pre-registered, n=30; W/L/T 1/3/26)
- **dqn_vs_heuristic**: Δ defects/100 = 0.0 CI [-0.762, 0.667] — inconclusive (pre-registered, n=30; W/L/T 5/3/22)
- **dqn_vs_explore**: Δ defects/100 = 0.381 CI [-0.286, 1.048] — inconclusive (pre-registered, n=30; W/L/T 8/3/19)
- **dqn_vs_coverage**: Δ defects/100 = 0.667 CI [0.0, 1.333] — inconclusive (pre-registered, n=30; W/L/T 9/3/18)
- **dqn_vs_random**: Δ defects/100 = 1.333 CI [0.381, 2.286] — A better (pre-registered, n=30; W/L/T 13/3/14)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.381 CI [0.095, 0.762] — A better (pre-registered, n=30; W/L/T 4/0/26)
- **explore_vs_random**: Δ defects/100 = 0.952 CI [0.19, 1.714] — A better (pre-registered, n=30; W/L/T 10/3/17)
- **explore_vs_coverage**: Δ defects/100 = 0.286 CI [-0.286, 0.857] — inconclusive (pre-registered, n=30; W/L/T 7/4/19)
- **explore_vs_heuristic**: Δ defects/100 = -0.381 CI [-1.143, 0.286] — inconclusive (pre-registered, n=30; W/L/T 5/8/17)
- **hybrid_vs_explore**: Δ defects/100 = 0.762 CI [0.095, 1.429] — A better (pre-registered, n=30; W/L/T 10/3/17)

## Per-template recall

| template | coverage | dqn | explore | heuristic | hybrid | random |
|---|---|---|---|---|---|---|
| B11 | 17/22 | 19/22 | 19/22 | 22/22 | 22/22 | 14/22 |
| B12 | 17/17 | 17/17 | 17/17 | 17/17 | 17/17 | 16/17 |
| B13 | 6/15 | 11/15 | 7/15 | 8/15 | 12/15 | 3/15 |

## Reproducibility

```json
{
  "run_id": "dev2-validation-fast",
  "started_at": "2026-11-24T06:32:56.472201+00:00",
  "git_sha": "b55ef43e646cbfc7d057ad6add21f9ddf70c6d3a-dirty",
  "split": "validation",
  "split_manifest_sha256": "d334d77ea4f5e28d96b8c8c522395aa0aa37d73a65df4dd10218aad68afd2b02",
  "bug_catalog_sha256": "47186671c6df53519e8e01892c89e3ff2e4b2c001696355312dda46fcfe1c302",
  "checkpoint": "artifacts/models/dqn_s222.zip",
  "checkpoint_sha256": "275719c48aa4374f2500aba6cbbd24442051c9b2d0135138b14829711011648d",
  "executor": "fast",
  "provider": "local",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": null
}
```
