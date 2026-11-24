# BugScout evaluation report — `llm-pilot-sealed2-8`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 8 | 4.643 | 0.52 (13/25) | 0.0 | 0 | 17.92 | 1.0 | 0 |
| hybrid | 8 | 5.0 | 0.56 (14/25) | 0.0 | 0 | 18.43 | 1.0 | 0 |
| llm | 8 | 4.643 | 0.52 (13/25) | 0.0 | 0 | 9.62 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **llm_vs_hybrid**: Δ defects/100 = -0.357 CI [-2.5, 1.429] — inconclusive (exploratory, n=8; W/L/T 2/2/4)
- **llm_vs_heuristic**: Δ defects/100 = 0.0 CI [-2.143, 1.786] — inconclusive (exploratory, n=8; W/L/T 3/2/3)
- **hybrid_vs_heuristic**: Δ defects/100 = 0.357 CI [0.0, 1.071] — inconclusive (exploratory, n=8; W/L/T 1/0/7)

## Per-template recall

| template | heuristic | hybrid | llm |
|---|---|---|---|
| B21 | 0/2 | 0/2 | 0/2 |
| B22 | 2/3 | 2/3 | 1/3 |
| B23 | 3/3 | 3/3 | 3/3 |
| B24 | 0/4 | 0/4 | 2/4 |
| B25 | 2/2 | 2/2 | 0/2 |
| B26 | 5/5 | 5/5 | 5/5 |
| B27 | 1/3 | 1/3 | 1/3 |
| B28 | 0/3 | 1/3 | 1/3 |

## Reproducibility

```json
{
  "run_id": "llm-pilot-sealed2-8",
  "started_at": "2026-11-24T18:07:46.477409+00:00",
  "git_sha": "53802bc0fc4f7ecf40cd5dc9fe500ab73374ec10",
  "split": "sealed2",
  "split_manifest_sha256": "c20424ae25dac8886b27ffecb98faf9b52ecbdcfb0aeed667fdb69cf03acf403",
  "bug_catalog_sha256": "1f4fe66e156e91c6e071c6db2dc0dd3cd26147670c06d7583c568e5fbbd2893e",
  "checkpoint": null,
  "checkpoint_sha256": null,
  "executor": "browser",
  "provider": "local",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": "131.0.6778.33"
}
```
