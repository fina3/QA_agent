# BugScout evaluation report — `llm-pilot-sealed2-8-v2`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| llm | 8 | 4.286 | 0.48 (12/25) | 0.0 | 0 | 9.92 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)


## Per-template recall

| template | llm |
|---|---|
| B21 | 0/2 |
| B22 | 1/3 |
| B23 | 3/3 |
| B24 | 0/4 |
| B25 | 0/2 |
| B26 | 5/5 |
| B27 | 2/3 |
| B28 | 1/3 |

## Reproducibility

```json
{
  "run_id": "llm-pilot-sealed2-8-v2",
  "started_at": "2026-11-26T06:59:29.778362+00:00",
  "git_sha": "229702bfbced70206d7821c757f504196c2bdb9f",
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
