# BugScout evaluation report — `curiosity-sealed2-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 40 | 3.786 | 0.589 (53/90) | 0.0 | 0 | 16.77 | 1.0 | 0 |
| hybrid | 40 | 3.857 | 0.6 (54/90) | 0.0 | 0 | 17.09 | 1.0 | 0 |
| ppo | 40 | 2.0 | 0.311 (28/90) | 0.0 | 0 | 11.79 | 1.0 | 0 |
| ppo_cur | 40 | 0.857 | 0.133 (12/90) | 0.0 | 0 | 6.17 | 1.0 | 0 |
| ppo_cur_nobug | 40 | 0.857 | 0.133 (12/90) | 0.0 | 0 | 24.58 | 1.0 | 0 |
| random | 40 | 2.143 | 0.333 (30/90) | 0.0 | 0 | 9.1 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **ppo_cur_vs_ppo**: Δ defects/100 = -1.143 CI [-1.714, -0.643] — B better (pre-registered, n=40; W/L/T 0/14/26)
- **ppo_cur_nobug_vs_ppo**: Δ defects/100 = -1.143 CI [-1.929, -0.286] — B better (pre-registered, n=40; W/L/T 7/19/14)
- **ppo_cur_vs_random**: Δ defects/100 = -1.286 CI [-2.0, -0.643] — B better (pre-registered, n=40; W/L/T 1/13/26)
- **ppo_cur_vs_heuristic**: Δ defects/100 = -2.929 CI [-3.714, -2.214] — B better (pre-registered, n=40; W/L/T 0/28/12)
- **ppo_cur_vs_hybrid**: Δ defects/100 = -3.0 CI [-3.857, -2.214] — B better (pre-registered, n=40; W/L/T 0/28/12)

## Per-template recall

| template | heuristic | hybrid | ppo | ppo_cur | ppo_cur_nobug | random |
|---|---|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 |
| B22 | 12/17 | 13/17 | 10/17 | 2/17 | 2/17 | 2/17 |
| B23 | 10/10 | 10/10 | 10/10 | 10/10 | 0/10 | 10/10 |
| B24 | 0/13 | 0/13 | 4/13 | 0/13 | 10/13 | 1/13 |
| B25 | 14/14 | 14/14 | 0/14 | 0/14 | 0/14 | 4/14 |
| B26 | 12/12 | 12/12 | 4/12 | 0/12 | 0/12 | 12/12 |
| B27 | 5/13 | 5/13 | 0/13 | 0/13 | 0/13 | 1/13 |

## Strata (recall)

- heuristic: single_step 22/22; multi_step 31/68
- hybrid: single_step 22/22; multi_step 32/68
- ppo: single_step 14/22; multi_step 14/68
- ppo_cur: single_step 10/22; multi_step 2/68
- ppo_cur_nobug: single_step 0/22; multi_step 12/68
- random: single_step 22/22; multi_step 8/68

## Reproducibility

```json
{
  "run_id": "curiosity-sealed2-fast",
  "started_at": "2026-11-26T07:00:47.937798+00:00",
  "git_sha": "a49ea7fb5179055ee23cc998bba68230e6ed3615",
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
