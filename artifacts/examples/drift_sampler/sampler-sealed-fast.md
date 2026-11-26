# BugScout evaluation report — `sampler-sealed-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| dqn | 40 | 2.429 | 0.425 (34/80) | 0.0 | 0 | 17.56 | 0.999 | 0 |
| dqn@0.1 | 40 | 3.0 | 0.525 (42/80) | 0.0 | 0 | 17.95 | 1.0 | 0 |
| heuristic | 40 | 4.571 | 0.8 (64/80) | 0.0 | 0 | 15.62 | 1.0 | 0 |
| hybrid | 40 | 4.429 | 0.775 (62/80) | 0.0 | 0 | 15.16 | 1.0 | 0 |
| ppo | 40 | 3.357 | 0.588 (47/80) | 0.0 | 0 | 16.66 | 1.0 | 0 |
| ppo@1 | 40 | 3.071 | 0.537 (43/80) | 0.0 | 0 | 20 | 1.0 | 0 |
| random | 40 | 1.929 | 0.338 (27/80) | 0.0 | 0 | 12.96 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_dqn@0.1**: Δ defects/100 = -0.571 CI [-1.214, 0.071] — inconclusive (pre-registered, n=40; W/L/T 5/13/22)
- **dqn_vs_heuristic**: Δ defects/100 = -2.143 CI [-2.857, -1.5] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **dqn_vs_ppo@1**: Δ defects/100 = -0.643 CI [-1.357, 0.071] — inconclusive (pre-registered, n=40; W/L/T 6/13/21)
- **dqn_vs_ppo**: Δ defects/100 = -0.929 CI [-1.857, 0.0] — inconclusive (pre-registered, n=40; W/L/T 6/15/19)
- **dqn_vs_hybrid**: Δ defects/100 = -2.0 CI [-2.643, -1.429] — B better (pre-registered, n=40; W/L/T 0/22/18)
- **dqn_vs_random**: Δ defects/100 = 0.5 CI [-0.071, 1.071] — inconclusive (pre-registered, n=40; W/L/T 12/4/24)
- **dqn@0.1_vs_dqn**: Δ defects/100 = 0.571 CI [-0.071, 1.214] — inconclusive (pre-registered, n=40; W/L/T 13/5/22)
- **ppo@1_vs_ppo**: Δ defects/100 = -0.286 CI [-1.143, 0.571] — inconclusive (pre-registered, n=40; W/L/T 8/14/18)
- **dqn@0.1_vs_random**: Δ defects/100 = 1.071 CI [0.357, 1.857] — A better (pre-registered, n=40; W/L/T 16/6/18)
- **dqn@0.1_vs_heuristic**: Δ defects/100 = -1.571 CI [-2.357, -0.857] — B better (pre-registered, n=40; W/L/T 4/20/16)
- **dqn@0.1_vs_hybrid**: Δ defects/100 = -1.429 CI [-2.143, -0.714] — B better (pre-registered, n=40; W/L/T 4/19/17)
- **ppo@1_vs_random**: Δ defects/100 = 1.143 CI [0.571, 1.714] — A better (pre-registered, n=40; W/L/T 16/2/22)
- **ppo@1_vs_heuristic**: Δ defects/100 = -1.5 CI [-2.143, -0.857] — B better (pre-registered, n=40; W/L/T 3/20/17)
- **ppo@1_vs_hybrid**: Δ defects/100 = -1.357 CI [-2.0, -0.714] — B better (pre-registered, n=40; W/L/T 4/20/16)

## Per-template recall

| template | dqn | dqn@0.1 | heuristic | hybrid | ppo | ppo@1 | random |
|---|---|---|---|---|---|---|---|
| B15 | 14/14 | 14/14 | 14/14 | 14/14 | 14/14 | 14/14 | 13/14 |
| B17 | 6/10 | 7/10 | 2/10 | 1/10 | 0/10 | 0/10 | 1/10 |
| B18 | 1/15 | 2/15 | 7/15 | 6/15 | 6/15 | 7/15 | 0/15 |
| B19 | 10/18 | 11/18 | 18/18 | 18/18 | 15/18 | 14/18 | 11/18 |
| B20 | 3/23 | 8/23 | 23/23 | 23/23 | 12/23 | 8/23 | 2/23 |

## Reproducibility

```json
{
  "run_id": "sampler-sealed-fast",
  "started_at": "2026-11-26T06:57:09.970451+00:00",
  "git_sha": "0aef0b80bd7d7495f38e9800ec8309449b6a247d",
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
