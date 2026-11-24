# BugScout evaluation report — `v2-oldsealed-fast-contaminated`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| coverage | 40 | 2.357 | 0.412 (33/80) | 0.0 | 0 | 12.03 | 1.0 | 0 |
| dqn | 40 | 2.429 | 0.425 (34/80) | 0.0 | 0 | 17.56 | 0.999 | 0 |
| explore | 40 | 2.786 | 0.487 (39/80) | 0.0 | 0 | 16.23 | 1.0 | 0 |
| heuristic | 40 | 4.571 | 0.8 (64/80) | 0.0 | 0 | 15.62 | 1.0 | 0 |
| hybrid | 40 | 4.429 | 0.775 (62/80) | 0.0 | 0 | 15.16 | 1.0 | 0 |
| random | 40 | 1.929 | 0.338 (27/80) | 0.0 | 0 | 12.96 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_hybrid**: Δ defects/100 = -2.0 CI [-2.643, -1.429] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **dqn_vs_heuristic**: Δ defects/100 = -2.143 CI [-2.857, -1.5] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **dqn_vs_explore**: Δ defects/100 = -0.357 CI [-0.929, 0.214] — inconclusive (pre-registered, n=40; W/L/T 4/9/27)
- **dqn_vs_coverage**: Δ defects/100 = 0.071 CI [-0.5, 0.571] — inconclusive (pre-registered, n=40; W/L/T 8/7/25)
- **dqn_vs_random**: Δ defects/100 = 0.5 CI [-0.071, 1.071] — inconclusive (pre-registered, n=40; W/L/T 12/4/24)
- **hybrid_vs_heuristic**: Δ defects/100 = -0.143 CI [-0.357, 0.0] — inconclusive (pre-registered, n=40; W/L/T 0/2/38)
- **explore_vs_random**: Δ defects/100 = 0.857 CI [0.286, 1.5] — A better (pre-registered, n=40; W/L/T 14/2/24)
- **explore_vs_coverage**: Δ defects/100 = 0.429 CI [-0.071, 0.929] — inconclusive (pre-registered, n=40; W/L/T 10/4/26)
- **explore_vs_heuristic**: Δ defects/100 = -1.786 CI [-2.286, -1.286] — B better (pre-registered, n=40; W/L/T 0/23/17)
- **hybrid_vs_explore**: Δ defects/100 = 1.643 CI [1.143, 2.143] — A better (pre-registered, n=40; W/L/T 21/0/19)

## Per-template recall

| template | coverage | dqn | explore | heuristic | hybrid | random |
|---|---|---|---|---|---|---|
| B15 | 14/14 | 14/14 | 14/14 | 14/14 | 14/14 | 13/14 |
| B17 | 1/10 | 6/10 | 1/10 | 2/10 | 1/10 | 1/10 |
| B18 | 1/15 | 1/15 | 4/15 | 7/15 | 6/15 | 0/15 |
| B19 | 15/18 | 10/18 | 16/18 | 18/18 | 18/18 | 11/18 |
| B20 | 2/23 | 3/23 | 4/23 | 23/23 | 23/23 | 2/23 |

## Strata (recall)

- coverage: shared_family_unseen_template 4/48; new_family 29/32
- dqn: shared_family_unseen_template 10/48; new_family 24/32
- explore: shared_family_unseen_template 9/48; new_family 30/32
- heuristic: shared_family_unseen_template 32/48; new_family 32/32
- hybrid: shared_family_unseen_template 30/48; new_family 32/32
- random: shared_family_unseen_template 3/48; new_family 24/32

## Reproducibility

```json
{
  "run_id": "v2-oldsealed-fast-contaminated",
  "started_at": "2026-11-24T06:34:23.623679+00:00",
  "git_sha": "4ea4f80b31356a9d9b22417c0d45358f0b0f5b64",
  "split": "sealed",
  "split_manifest_sha256": "c63b50b3483d7a4d284af8644a352ce2641b74c9beba0049507be32607420b92",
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
