# BugScout evaluation report — `v2-sealed2-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| coverage | 40 | 3.214 | 0.5 (45/90) | 0.0 | 0 | 13.18 | 1.0 | 0 |
| dqn | 40 | 2.571 | 0.4 (36/90) | 0.0 | 0 | 4.47 | 0.998 | 0 |
| explore | 40 | 2.786 | 0.433 (39/90) | 0.0 | 0 | 12.56 | 1.0 | 0 |
| heuristic | 40 | 3.786 | 0.589 (53/90) | 0.0 | 0 | 16.77 | 1.0 | 0 |
| hybrid | 40 | 3.857 | 0.6 (54/90) | 0.0 | 0 | 17.09 | 1.0 | 0 |
| random | 40 | 2.143 | 0.333 (30/90) | 0.0 | 0 | 9.1 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **dqn_vs_hybrid**: Δ defects/100 = -1.286 CI [-1.929, -0.714] — B better (pre-registered, n=40; W/L/T 1/16/23)
- **dqn_vs_heuristic**: Δ defects/100 = -1.214 CI [-1.786, -0.643] — B better (pre-registered, n=40; W/L/T 1/15/24)
- **dqn_vs_explore**: Δ defects/100 = -0.214 CI [-0.857, 0.429] — inconclusive (pre-registered, n=40; W/L/T 8/10/22)
- **dqn_vs_coverage**: Δ defects/100 = -0.643 CI [-1.286, 0.0] — inconclusive (pre-registered, n=40; W/L/T 6/14/20)
- **dqn_vs_random**: Δ defects/100 = 0.429 CI [-0.143, 1.0] — inconclusive (pre-registered, n=40; W/L/T 9/3/28)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.071 CI [0.0, 0.214] — inconclusive (pre-registered, n=40; W/L/T 1/0/39)
- **explore_vs_random**: Δ defects/100 = 0.643 CI [0.143, 1.214] — A better (pre-registered, n=40; W/L/T 11/3/26)
- **explore_vs_coverage**: Δ defects/100 = -0.429 CI [-1.0, 0.143] — inconclusive (pre-registered, n=40; W/L/T 3/10/27)
- **explore_vs_heuristic**: Δ defects/100 = -1.0 CI [-1.643, -0.357] — B better (pre-registered, n=40; W/L/T 2/16/22)
- **hybrid_vs_explore**: Δ defects/100 = 1.071 CI [0.429, 1.714] — A better (pre-registered, n=40; W/L/T 17/2/21)

## Per-template recall

| template | coverage | dqn | explore | heuristic | hybrid | random |
|---|---|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 |
| B22 | 8/17 | 13/17 | 3/17 | 12/17 | 13/17 | 2/17 |
| B23 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| B24 | 2/13 | 0/13 | 1/13 | 0/13 | 0/13 | 1/13 |
| B25 | 12/14 | 0/14 | 11/14 | 14/14 | 14/14 | 4/14 |
| B26 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 |
| B27 | 1/13 | 1/13 | 2/13 | 5/13 | 5/13 | 1/13 |

## Strata (recall)

- coverage: single_step 22/22; multi_step 23/68
- dqn: single_step 22/22; multi_step 14/68
- explore: single_step 22/22; multi_step 17/68
- heuristic: single_step 22/22; multi_step 31/68
- hybrid: single_step 22/22; multi_step 32/68
- random: single_step 22/22; multi_step 8/68

## Reproducibility

```json
{
  "run_id": "v2-sealed2-fast",
  "started_at": "2026-11-24T07:00:33.699772+00:00",
  "git_sha": "85b10963a5e6c11a533e9d6b5f276647f5884909",
  "split": "sealed2",
  "split_manifest_sha256": "c20424ae25dac8886b27ffecb98faf9b52ecbdcfb0aeed667fdb69cf03acf403",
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
