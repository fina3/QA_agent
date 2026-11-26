# BugScout evaluation report — `curiosity-sealed-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 40 | 4.571 | 0.8 (64/80) | 0.0 | 0 | 15.62 | 1.0 | 0 |
| hybrid | 40 | 4.429 | 0.775 (62/80) | 0.0 | 0 | 15.16 | 1.0 | 0 |
| ppo | 40 | 3.357 | 0.588 (47/80) | 0.0 | 0 | 16.66 | 1.0 | 0 |
| ppo_cur | 40 | 2.643 | 0.463 (37/80) | 0.0 | 0 | 5.84 | 1.0 | 0 |
| ppo_cur_nobug | 40 | 0.786 | 0.138 (11/80) | 0.0 | 0 | 12.55 | 1.0 | 0 |
| random | 40 | 1.929 | 0.338 (27/80) | 0.0 | 0 | 12.96 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **ppo_cur_vs_ppo**: Δ defects/100 = -0.714 CI [-1.429, 0.0] — inconclusive (pre-registered, n=40; W/L/T 5/14/21)
- **ppo_cur_nobug_vs_ppo**: Δ defects/100 = -2.571 CI [-3.429, -1.714] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **ppo_cur_vs_random**: Δ defects/100 = 0.714 CI [0.214, 1.286] — A better (pre-registered, n=40; W/L/T 11/2/27)
- **ppo_cur_vs_heuristic**: Δ defects/100 = -1.929 CI [-2.429, -1.429] — B better (pre-registered, n=40; W/L/T 0/25/15)
- **ppo_cur_vs_hybrid**: Δ defects/100 = -1.786 CI [-2.214, -1.357] — B better (pre-registered, n=40; W/L/T 0/24/16)

## Per-template recall

| template | heuristic | hybrid | ppo | ppo_cur | ppo_cur_nobug | random |
|---|---|---|---|---|---|---|
| B15 | 14/14 | 14/14 | 14/14 | 14/14 | 10/14 | 13/14 |
| B17 | 2/10 | 1/10 | 0/10 | 0/10 | 1/10 | 1/10 |
| B18 | 7/15 | 6/15 | 6/15 | 2/15 | 0/15 | 0/15 |
| B19 | 18/18 | 18/18 | 15/18 | 18/18 | 0/18 | 11/18 |
| B20 | 23/23 | 23/23 | 12/23 | 3/23 | 0/23 | 2/23 |

## Strata (recall)

- heuristic: shared_family_unseen_template 32/48; new_family 32/32
- hybrid: shared_family_unseen_template 30/48; new_family 32/32
- ppo: shared_family_unseen_template 18/48; new_family 29/32
- ppo_cur: shared_family_unseen_template 5/48; new_family 32/32
- ppo_cur_nobug: shared_family_unseen_template 1/48; new_family 10/32
- random: shared_family_unseen_template 3/48; new_family 24/32

## Reproducibility

```json
{
  "run_id": "curiosity-sealed-fast",
  "started_at": "2026-11-26T07:00:55.036693+00:00",
  "git_sha": "a49ea7fb5179055ee23cc998bba68230e6ed3615",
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
