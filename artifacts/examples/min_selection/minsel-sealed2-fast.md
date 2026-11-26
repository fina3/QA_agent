# BugScout evaluation report — `minsel-sealed2-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 40 | 3.786 | 0.589 (53/90) | 0.0 | 0 | 16.77 | 1.0 | 0 |
| ppo | 40 | 2.0 | 0.311 (28/90) | 0.0 | 0 | 11.79 | 1.0 | 0 |
| ppo_min | 40 | 2.786 | 0.433 (39/90) | 0.0 | 0 | 11.26 | 1.0 | 0 |
| random | 40 | 2.143 | 0.333 (30/90) | 0.0 | 0 | 9.1 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **ppo_min_vs_ppo**: Δ defects/100 = 0.786 CI [0.071, 1.5] — A better (pre-registered, n=40; W/L/T 12/5/23)
- **ppo_min_vs_random**: Δ defects/100 = 0.643 CI [-0.143, 1.429] — inconclusive (pre-registered, n=40; W/L/T 15/7/18)
- **ppo_min_vs_heuristic**: Δ defects/100 = -1.0 CI [-1.714, -0.286] — B better (pre-registered, n=40; W/L/T 6/19/15)

## Per-template recall

| template | heuristic | ppo | ppo_min | random |
|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 |
| B22 | 12/17 | 10/17 | 9/17 | 2/17 |
| B23 | 10/10 | 10/10 | 10/10 | 10/10 |
| B24 | 0/13 | 4/13 | 1/13 | 1/13 |
| B25 | 14/14 | 0/14 | 0/14 | 4/14 |
| B26 | 12/12 | 4/12 | 10/12 | 12/12 |
| B27 | 5/13 | 0/13 | 9/13 | 1/13 |

## Reproducibility

```json
{
  "run_id": "minsel-sealed2-fast",
  "started_at": "2026-11-26T07:04:34.616707+00:00",
  "git_sha": "6d6d8ccccc2b86e2ef4d92af350d766e8fd97aee",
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
