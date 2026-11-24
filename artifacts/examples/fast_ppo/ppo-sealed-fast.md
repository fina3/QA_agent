# BugScout evaluation report — `ppo-sealed-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| dqn | 40 | 2.429 | 0.425 (34/80) | 0.0 | 0 | 17.56 | 0.999 | 0 |
| heuristic | 40 | 4.571 | 0.8 (64/80) | 0.0 | 0 | 15.62 | 1.0 | 0 |
| hybrid | 40 | 4.429 | 0.775 (62/80) | 0.0 | 0 | 15.16 | 1.0 | 0 |
| ppo | 40 | 3.357 | 0.588 (47/80) | 0.0 | 0 | 16.66 | 1.0 | 0 |
| random | 40 | 1.929 | 0.338 (27/80) | 0.0 | 0 | 12.96 | 1.0 | 0 |
| rppo | 40 | 2.643 | 0.463 (37/80) | 0.0 | 0 | 13.49 | 0.989 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_ppo**: Δ defects/100 = -0.929 CI [-1.857, 0.0] — inconclusive (pre-registered, n=40; W/L/T 6/15/19)
- **dqn_vs_heuristic**: Δ defects/100 = -2.143 CI [-2.857, -1.5] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **dqn_vs_rppo**: Δ defects/100 = -0.214 CI [-1.0, 0.571] — inconclusive (pre-registered, n=40; W/L/T 9/10/21)
- **dqn_vs_hybrid**: Δ defects/100 = -2.0 CI [-2.643, -1.429] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **dqn_vs_random**: Δ defects/100 = 0.5 CI [-0.071, 1.071] — inconclusive (pre-registered, n=40; W/L/T 12/4/24)
- **hybrid_vs_heuristic**: Δ defects/100 = -0.143 CI [-0.357, 0.0] — inconclusive (pre-registered, n=40; W/L/T 0/2/38)

## Per-template recall

| template | dqn | heuristic | hybrid | ppo | random | rppo |
|---|---|---|---|---|---|---|
| B15 | 14/14 | 14/14 | 14/14 | 14/14 | 13/14 | 11/14 |
| B17 | 6/10 | 2/10 | 1/10 | 0/10 | 1/10 | 0/10 |
| B18 | 1/15 | 7/15 | 6/15 | 6/15 | 0/15 | 0/15 |
| B19 | 10/18 | 18/18 | 18/18 | 15/18 | 11/18 | 14/18 |
| B20 | 3/23 | 23/23 | 23/23 | 12/23 | 2/23 | 12/23 |

## Strata (recall)

- dqn: shared_family_unseen_template 10/48; new_family 24/32
- heuristic: shared_family_unseen_template 32/48; new_family 32/32
- hybrid: shared_family_unseen_template 30/48; new_family 32/32
- ppo: shared_family_unseen_template 18/48; new_family 29/32
- random: shared_family_unseen_template 3/48; new_family 24/32
- rppo: shared_family_unseen_template 12/48; new_family 25/32

## Reproducibility

```json
{
  "run_id": "ppo-sealed-fast",
  "started_at": "2026-11-24T18:06:35.389462+00:00",
  "git_sha": "69d6d632ed279421f2e9a7dbd92bf8bedbc4a56c-dirty",
  "split": "sealed",
  "split_manifest_sha256": "c63b50b3483d7a4d284af8644a352ce2641b74c9beba0049507be32607420b92",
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
