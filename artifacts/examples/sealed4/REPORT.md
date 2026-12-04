# BugScout evaluation report — `sealed4-qa4`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed4** with the **browser** executor.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| heuristic | 40 | 3.857 | 0.505 (54/107) | 0.0 | 0 | 17.8 | 1.0 | 0 |
| hybrid_obs | 40 | 4.357 | 0.57 (61/107) | 0.0 | 0 | 19.33 | 1.0 | 0 |
| llm | 40 | 3.214 | 0.421 (45/107) | 0.0 | 0 | 16.8 | 1.0 | 0 |
| random | 40 | 2.286 | 0.299 (32/107) | 0.0 | 0 | 14.69 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)

- **hybrid_obs_vs_llm**: Δ defects/100 = 1.143 CI [0.5, 1.786] — A better (pre-registered, n=40; W/L/T 16/2/22)
- **hybrid_obs_vs_heuristic**: Δ defects/100 = 0.5 CI [0.071, 1.0] — A better (pre-registered, n=40; W/L/T 7/1/32)
- **hybrid_obs_vs_random**: Δ defects/100 = 2.071 CI [1.286, 2.857] — A better (pre-registered, n=40; W/L/T 21/1/18)
- **llm_vs_heuristic**: Δ defects/100 = -0.643 CI [-1.214, -0.071] — B better (pre-registered, n=40; W/L/T 3/12/25)
- **llm_vs_random**: Δ defects/100 = 0.929 CI [0.286, 1.643] — A better (pre-registered, n=40; W/L/T 15/5/20)

## Per-template recall

| template | heuristic | hybrid_obs | llm | random |
|---|---|---|---|---|
| B37 | 0/6 | 0/6 | 0/6 | 0/6 |
| B38 | 12/17 | 12/17 | 2/17 | 0/17 |
| B39 | 0/16 | 7/16 | 5/16 | 7/16 |
| B40 | 12/12 | 12/12 | 12/12 | 12/12 |
| B41 | 10/15 | 10/15 | 7/15 | 1/15 |
| B42 | 14/14 | 14/14 | 14/14 | 1/14 |
| B43 | 0/15 | 0/15 | 1/15 | 6/15 |
| B44 | 6/12 | 6/12 | 4/12 | 5/12 |

## Reproducibility

```json
{
  "run_id": "sealed4-qa4",
  "started_at": "2026-12-03T22:03:59.309946+00:00",
  "git_sha": "5d5372d8213f64782f7c6a403aa8e51947ac758a",
  "split": "sealed4",
  "split_manifest_sha256": "e50f98bfda94b40eb9da68ec36e2866dc81c03456bc56f8744740a8a0bc5868c",
  "bug_catalog_sha256": "1a3fb4d37d4fae0f4c6cff2c1d2978490d72b91143f6bae256ac581e5491bdef",
  "checkpoint": null,
  "checkpoint_sha256": null,
  "executor": "browser",
  "provider": "local",
  "order_seed": 2026,
  "baseline_seed": 7,
  "browser_version": "131.0.6778.33"
}
```
