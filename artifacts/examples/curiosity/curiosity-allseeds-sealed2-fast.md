# BugScout evaluation report — `curiosity-allseeds-sealed2-fast`

Using data available as of the start of each episode (fresh seeded app) to evaluate policies over 35-action episodes on split **sealed2** with the **fast** executor.

> Fast-simulator results. They do not substantiate claims about real GUI testing; only browser runs on the sealed split do.

| policy | episodes | defects/100 actions | recall (detectable) | FP rate | unmapped verified | mean actions→1st | valid frac | harness errors |
|---|---|---|---|---|---|---|---|---|
| cur_nobug_s111 | 40 | 0.857 | 0.133 (12/90) | 0.0 | 0 | 24.58 | 1.0 | 0 |
| cur_nobug_s222 | 40 | 0.0 | 0.0 (0/90) | 0.0 | 0 | None | 1.0 | 0 |
| cur_nobug_s333 | 40 | 0.0 | 0.0 (0/90) | 0.0 | 0 | None | 1.0 | 0 |
| cur_s111 | 40 | 0.0 | 0.0 (0/90) | 0.0 | 0 | None | 1.0 | 0 |
| cur_s222 | 40 | 1.286 | 0.2 (18/90) | 0.0 | 0 | 10.94 | 1.0 | 0 |
| cur_s333 | 40 | 0.857 | 0.133 (12/90) | 0.0 | 0 | 6.17 | 1.0 | 0 |

## Paired comparisons (bootstrap over scenarios, 95% CI)


## Per-template recall

| template | cur_nobug_s111 | cur_nobug_s222 | cur_nobug_s333 | cur_s111 | cur_s222 | cur_s333 |
|---|---|---|---|---|---|---|
| B21 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 | 0/11 |
| B22 | 2/17 | 0/17 | 0/17 | 0/17 | 4/17 | 2/17 |
| B23 | 0/10 | 0/10 | 0/10 | 0/10 | 10/10 | 10/10 |
| B24 | 10/13 | 0/13 | 0/13 | 0/13 | 0/13 | 0/13 |
| B25 | 0/14 | 0/14 | 0/14 | 0/14 | 0/14 | 0/14 |
| B26 | 0/12 | 0/12 | 0/12 | 0/12 | 4/12 | 0/12 |
| B27 | 0/13 | 0/13 | 0/13 | 0/13 | 0/13 | 0/13 |

## Reproducibility

```json
{
  "run_id": "curiosity-allseeds-sealed2-fast",
  "started_at": "2026-11-26T07:01:11.650551+00:00",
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
