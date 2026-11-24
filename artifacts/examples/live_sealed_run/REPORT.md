# BugScout evaluation report — `20261124T040828Z_devbox-sealed-live_fe011a`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| coverage | 40 | 4.857 | 0.618 (68/110) | 0.0 | 1 | 9.85 | 1.0 | 0 |
| dqn | 40 | 4.071 | 0.518 (57/110) | 0.0 | 0 | 13.11 | 0.999 | 0 |
| heuristic | 40 | 6.714 | 0.855 (94/110) | 0.0 | 0 | 11.26 | 1.0 | 0 |
| random | 40 | 4.0 | 0.509 (56/110) | 0.0 | 0 | 10.38 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_coverage**: Δ defects/100 = -0.786 CI [-1.5, -0.143] — B better (pre-registered, n=40; W/L/T 6/15/19)
- **dqn_vs_heuristic**: Δ defects/100 = -2.643 CI [-3.357, -1.929] — B better (pre-registered, n=40; W/L/T 0/25/15)
- **dqn_vs_random**: Δ defects/100 = 0.071 CI [-0.643, 0.786] — inconclusive (pre-registered, n=40; W/L/T 9/7/24)

## Per-template recall

| template | coverage | dqn | heuristic | random |
|---|---|---|---|---|
| B14 | 16/16 | 16/16 | 16/16 | 16/16 |
| B15 | 14/14 | 14/14 | 14/14 | 13/14 |
| B16 | 14/14 | 7/14 | 14/14 | 13/14 |
| B17 | 2/10 | 6/10 | 2/10 | 1/10 |
| B18 | 2/15 | 1/15 | 7/15 | 0/15 |
| B19 | 17/18 | 10/18 | 18/18 | 11/18 |
| B20 | 3/23 | 3/23 | 23/23 | 2/23 |

## Strata (recall)

- coverage: shared_family_unseen_template 7/48; new_family 61/62
- dqn: shared_family_unseen_template 10/48; new_family 47/62
- heuristic: shared_family_unseen_template 32/48; new_family 62/62
- random: shared_family_unseen_template 3/48; new_family 53/62

## Reproducibility

```json
{
  "run_id": "20261124T040828Z_devbox-sealed-live_fe011a",
  "started_at": "2026-11-24T04:08:28.891425+00:00",
  "git_sha": "e3a8e2dd4d83925724cb47ea39a88e9c0b664c52",
  "split": "sealed",
  "split_manifest_sha256": "c63b50b3483d7a4d284af8644a352ce2641b74c9beba0049507be32607420b92",
  "bug_catalog_sha256": "47186671c6df53519e8e01892c89e3ff2e4b2c001696355312dda46fcfe1c302",
  "checkpoint": "artifacts/models/dqn_s222.zip",
  "checkpoint_sha256": "275719c48aa4374f2500aba6cbbd24442051c9b2d0135138b14829711011648d",
  "executor": "browser",
  "provider": "namespace",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": "131.0.6778.33"
}
```
