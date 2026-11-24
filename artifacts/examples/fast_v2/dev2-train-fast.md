# BugScout evaluation report — `dev2-train-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **train** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| coverage | 100 | 6.0 | 0.811 (210/259) | 0.0 | 0 | 13.55 | 1.0 | 0 |
| dqn | 100 | 2.371 | 0.32 (83/259) | 0.0 | 0 | 14 | 0.997 | 0 |
| explore | 100 | 5.829 | 0.788 (204/259) | 0.0 | 0 | 14.62 | 1.0 | 0 |
| heuristic | 100 | 5.914 | 0.799 (207/259) | 0.0 | 0 | 13.11 | 1.0 | 0 |
| hybrid | 100 | 6.143 | 0.83 (215/259) | 0.0 | 0 | 13.69 | 1.0 | 0 |
| random | 100 | 4.4 | 0.595 (154/259) | 0.0 | 0 | 14.16 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_hybrid**: Δ defects/100 = -3.771 CI [-4.429, -3.114] — B better (pre-registered, n=100; W/L/T 3/69/28)
- **dqn_vs_heuristic**: Δ defects/100 = -3.543 CI [-4.171, -2.886] — B better (pre-registered, n=100; W/L/T 4/67/29)
- **dqn_vs_explore**: Δ defects/100 = -3.457 CI [-4.029, -2.829] — B better (pre-registered, n=100; W/L/T 2/69/29)
- **dqn_vs_coverage**: Δ defects/100 = -3.629 CI [-4.257, -2.971] — B better (pre-registered, n=100; W/L/T 3/67/30)
- **dqn_vs_random**: Δ defects/100 = -2.029 CI [-2.6, -1.429] — B better (pre-registered, n=100; W/L/T 9/54/37)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.229 CI [0.0, 0.457] — inconclusive (pre-registered, n=100; W/L/T 10/3/87)
- **explore_vs_random**: Δ defects/100 = 1.429 CI [0.971, 1.886] — A better (pre-registered, n=100; W/L/T 42/7/51)
- **explore_vs_coverage**: Δ defects/100 = -0.171 CI [-0.543, 0.2] — inconclusive (pre-registered, n=100; W/L/T 14/20/66)
- **explore_vs_heuristic**: Δ defects/100 = -0.086 CI [-0.486, 0.314] — inconclusive (pre-registered, n=100; W/L/T 14/16/70)
- **hybrid_vs_explore**: Δ defects/100 = 0.314 CI [-0.029, 0.686] — inconclusive (pre-registered, n=100; W/L/T 19/11/70)

## Per-template recall

| template | coverage | dqn | explore | heuristic | hybrid | random |
|---|---|---|---|---|---|---|
| B01 | 28/28 | 8/28 | 28/28 | 28/28 | 28/28 | 28/28 |
| B02 | 25/28 | 1/28 | 20/28 | 18/28 | 21/28 | 23/28 |
| B03 | 19/20 | 20/20 | 20/20 | 15/20 | 15/20 | 17/20 |
| B04 | 31/33 | 12/33 | 32/33 | 26/33 | 27/33 | 30/33 |
| B05 | 0/22 | 0/22 | 0/22 | 0/22 | 0/22 | 0/22 |
| B06 | 24/30 | 29/30 | 23/30 | 30/30 | 30/30 | 16/30 |
| B07 | 20/28 | 0/28 | 18/28 | 28/28 | 28/28 | 6/28 |
| B08 | 24/24 | 0/24 | 23/24 | 19/24 | 23/24 | 16/24 |
| B09 | 23/26 | 13/26 | 25/26 | 26/26 | 26/26 | 13/26 |
| B10 | 16/20 | 0/20 | 15/20 | 17/20 | 17/20 | 5/20 |

## Reproducibility

```json
{
  "run_id": "dev2-train-fast",
  "started_at": "2026-11-24T06:32:40.648062+00:00",
  "git_sha": "b55ef43e646cbfc7d057ad6add21f9ddf70c6d3a-dirty",
  "split": "train",
  "split_manifest_sha256": "8a2b15f92dde47bfa4cd5d275f476d7a3390a7c4f1fb087939053432792e0093",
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
