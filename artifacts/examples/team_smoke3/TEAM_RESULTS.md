# QA team study - `team-smoke3` (2 scenarios, 60 actions per scenario per condition)

| metric | solo | swarm | planned |
|---|---|---|---|
| scenarios | 2 | 2 | 2 |
| verified_bugs | 1 | 1 | 0 |
| verified_bugs_per_scenario | 0.5 | 0.5 | 0.0 |
| recall | 0.333 | 0.333 | 0.0 |
| precision | 1.0 | 1.0 | None |
| distinct_claims | 1 | 2 | 0 |
| raw_recall_unverified | 0.333 | 0.333 | 0.0 |
| duplicate_reports | 0 | 1 | 0 |
| coverage_controls_mean | 24.0 | 20.0 | 24.0 |
| overlap_controls_mean | None | 0.625 | 0.275 |
| wall_clock_s_mean | 304.6 | 85.2 | 122.4 |
| first_verified_s_median | 209.6 | 62.7 | None |
| llm_calls | 122 | 128 | 130 |
| tokens | 7528044 | 7511189 | 7716605 |
| worker_cost_usd | 9.12 | 8.83 | 9.17 |
| verifier_cost_usd | 1.203 | 2.296 | 1.677 |
| replay_actions | 184 | 214 | 84 |
| usd_per_verified_bug | 10.325 | 11.13 | None |
| verified_bugs_per_hour | 5.91 | 21.13 | 0.0 |
| worker_errors | 0 | 0 | 0 |
| action_failure_share | 0.008 | 0.0 | 0.0 |

## Hypotheses (paired bootstrap over scenarios, 2000 resamples, seed 2026)
```json
{
 "H1_verified_bugs_per_scenario_planned_minus_swarm": {
  "point": -0.5,
  "ci95": [
   -1.0,
   0.0
  ]
 },
 "H2_verified_bugs_per_scenario_planned_minus_solo": {
  "point": -0.5,
  "ci95": [
   -1.0,
   0.0
  ]
 },
 "H3_verified_bugs_per_scenario_swarm_minus_solo": {
  "point": 0.0,
  "ci95": [
   0.0,
   0.0
  ]
 },
 "H4_control_overlap_planned_minus_swarm": {
  "point": -0.351,
  "ci95": [
   -0.401,
   -0.301
  ]
 },
 "coverage_planned_minus_swarm": {
  "point": 4.0,
  "ci95": [
   1.0,
   7.0
  ]
 }
}
```

## Verified bugs per scenario

| scenario | injected | solo | swarm | planned |
|---|---|---|---|---|
| sealed4-003 | 0 | - | - | - |
| sealed4-010 | 3 | B42 | B38 | - |
