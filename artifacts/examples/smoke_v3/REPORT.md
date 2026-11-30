# BugScout evaluation report — `smoke-v3-validation`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **validation** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| llm | 2 | 1.429 | 0.5 (1/2) | 0.0 | 0 | 12 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)


## Per-template recall

| template | llm |
|---|---|
| B11 | 0/1 |
| B12 | 1/1 |

## Reproducibility

```json
{
  "run_id": "smoke-v3-validation",
  "started_at": "2026-11-30T08:06:27.923895+00:00",
  "git_sha": "953205457d5264b55f7d25dc74b1e892394d9326-dirty",
  "split": "validation",
  "split_manifest_sha256": "d334d77ea4f5e28d96b8c8c522395aa0aa37d73a65df4dd10218aad68afd2b02",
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
