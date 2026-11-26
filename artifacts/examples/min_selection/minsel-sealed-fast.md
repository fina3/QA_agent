# BugScout evaluation report — `minsel-sealed-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 40 | 4.571 | 0.8 (64/80) | 0.0 | 0 | 15.62 | 1.0 | 0 |
| ppo | 40 | 3.357 | 0.588 (47/80) | 0.0 | 0 | 16.66 | 1.0 | 0 |
| ppo_min | 40 | 2.786 | 0.487 (39/80) | 0.0 | 0 | 10.64 | 1.0 | 0 |
| random | 40 | 1.929 | 0.338 (27/80) | 0.0 | 0 | 12.96 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **ppo_min_vs_ppo**: Δ defects/100 = -0.571 CI [-1.286, 0.071] — inconclusive (pre-registered, n=40; W/L/T 6/12/22)
- **ppo_min_vs_random**: Δ defects/100 = 0.857 CI [0.286, 1.5] — A better (pre-registered, n=40; W/L/T 15/4/21)
- **ppo_min_vs_heuristic**: Δ defects/100 = -1.786 CI [-2.286, -1.286] — B better (pre-registered, n=40; W/L/T 1/24/15)

## Per-template recall

| template | heuristic | ppo | ppo_min | random |
|---|---|---|---|---|
| B15 | 14/14 | 14/14 | 14/14 | 13/14 |
| B17 | 2/10 | 0/10 | 0/10 | 1/10 |
| B18 | 7/15 | 6/15 | 6/15 | 0/15 |
| B19 | 18/18 | 15/18 | 17/18 | 11/18 |
| B20 | 23/23 | 12/23 | 2/23 | 2/23 |

## Reproducibility

```json
{
  "run_id": "minsel-sealed-fast",
  "started_at": "2026-11-26T07:04:40.098860+00:00",
  "git_sha": "6d6d8ccccc2b86e2ef4d92af350d766e8fd97aee",
  "split": "sealed",
  "split_manifest_sha256": "c63b50b3483d7a4d284af8644a352ce2641b74c9beba0049507be32607420b92",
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
