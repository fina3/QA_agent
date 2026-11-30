# BugScout evaluation report — `sealed3-llm-v3`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed3** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 40 | 3.643 | 0.443 (51/115) | 0.0 | 0 | 9.45 | 1.0 | 0 |
| hybrid | 40 | 3.857 | 0.47 (54/115) | 0.0 | 0 | 10.57 | 1.0 | 0 |
| llm | 40 | 3.071 | 0.374 (43/115) | 0.0 | 0 | 12.53 | 1.0 | 0 |
| random | 40 | 3.571 | 0.435 (50/115) | 0.0 | 0 | 15.92 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **llm_vs_hybrid**: Δ defects/100 = -0.786 CI [-1.5, -0.071] — B better (pre-registered, n=40; W/L/T 5/13/22)
- **llm_vs_heuristic**: Δ defects/100 = -0.571 CI [-1.357, 0.214] — inconclusive (pre-registered, n=40; W/L/T 6/11/23)
- **llm_vs_random**: Δ defects/100 = -0.5 CI [-1.286, 0.286] — inconclusive (pre-registered, n=40; W/L/T 9/16/15)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.214 CI [-0.071, 0.5] — inconclusive (pre-registered, n=40; W/L/T 4/1/35)
- **hybrid_vs_random**: Δ defects/100 = 0.286 CI [-0.5, 1.071] — inconclusive (pre-registered, n=40; W/L/T 14/8/18)
- **heuristic_vs_random**: Δ defects/100 = 0.071 CI [-0.786, 0.929] — inconclusive (pre-registered, n=40; W/L/T 11/8/21)

## Per-template recall

| template | heuristic | hybrid | llm | random |
|---|---|---|---|---|
| B29 | 2/22 | 2/22 | 3/22 | 3/22 |
| B30 | 0/15 | 0/15 | 0/15 | 1/15 |
| B31 | 16/16 | 16/16 | 16/16 | 10/16 |
| B32 | 4/11 | 4/11 | 1/11 | 9/11 |
| B33 | 4/8 | 6/8 | 5/8 | 5/8 |
| B34 | 9/13 | 10/13 | 8/13 | 10/13 |
| B35 | 0/14 | 0/14 | 0/14 | 1/14 |
| B36 | 16/16 | 16/16 | 10/16 | 11/16 |

## Reproducibility

```json
{
  "run_id": "sealed3-llm-v3",
  "started_at": "2026-11-30T08:24:29.597822+00:00",
  "git_sha": "365b3c540c393dab19b9077dc024dfbbb2d73417-dirty",
  "split": "sealed3",
  "split_manifest_sha256": "663cfcbe5a519dab3a436b97be896150007946f0497480065e239b9e30a0076e",
  "bug_catalog_sha256": "e55de30d187764050fb07f2a9ab2b3ac89cef28e8538eff2c3438b5db03766b7",
  "checkpoint": null,
  "checkpoint_sha256": null,
  "executor": "browser",
  "provider": "local",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": "131.0.6778.33"
}
```
