# QA team study - `sealed5-team` (24 scenarios, 60 actions per scenario per condition)

| metric | solo | swarm | planned |
|---|---|---|---|
| scenarios | 24 | 24 | 24 |
| verified_bugs | 20 | 26 | 22 |
| verified_bugs_per_scenario | 0.833 | 1.083 | 0.917 |
| recall | 0.426 | 0.553 | 0.468 |
| precision | 0.8 | 0.844 | 0.759 |
| distinct_claims | 25 | 32 | 29 |
| raw_recall_unverified | 0.426 | 0.553 | 0.468 |
| duplicate_reports | 0 | 17 | 0 |
| coverage_controls_mean | 25.46 | 18.92 | 26.04 |
| overlap_controls_mean | None | 0.681 | 0.23 |
| wall_clock_s_mean | 300.0 | 94.5 | 122.6 |
| first_verified_s_median | 67.6 | 32.0 | 72.8 |
| llm_calls | 1464 | 1536 | 1560 |
| tokens | 90959195 | 89988554 | 93253711 |
| worker_cost_usd | 110.58 | 106.35 | 110.53 |
| verifier_cost_usd | 16.933 | 31.616 | 20.209 |
| replay_actions | 2454 | 2112 | 1140 |
| usd_per_verified_bug | 6.376 | 5.306 | 5.943 |
| verified_bugs_per_hour | 10.0 | 41.25 | 26.91 |
| worker_errors | 0 | 0 | 0 |
| action_failure_share | 0.0 | 0.0 | 0.0 |

## Hypotheses (paired bootstrap over scenarios, 2000 resamples, seed 2026)
```json
{
 "H1_verified_bugs_per_scenario_planned_minus_swarm": {
  "point": -0.167,
  "ci95": [
   -0.5,
   0.167
  ]
 },
 "H2_verified_bugs_per_scenario_planned_minus_solo": {
  "point": 0.083,
  "ci95": [
   -0.208,
   0.417
  ]
 },
 "H3_verified_bugs_per_scenario_swarm_minus_solo": {
  "point": 0.25,
  "ci95": [
   0.042,
   0.5
  ]
 },
 "H4_control_overlap_planned_minus_swarm": {
  "point": -0.451,
  "ci95": [
   -0.501,
   -0.392
  ]
 },
 "coverage_planned_minus_swarm": {
  "point": 7.125,
  "ci95": [
   6.208,
   8.0
  ]
 }
}
```

## Verified bugs per scenario

| scenario | injected | solo | swarm | planned |
|---|---|---|---|---|
| sealed5-000 | 0 | - | - | - |
| sealed5-001 | 0 | - | - | - |
| sealed5-003 | 0 | - | - | - |
| sealed5-004 | 2 | - | B51 | B47 |
| sealed5-005 | 2 | B50 | B50 | B50 |
| sealed5-006 | 3 | B49 | B49 | - |
| sealed5-007 | 1 | B48 | B48 | - |
| sealed5-008 | 3 | B48,B50 | B48,B50 | B46,B50 |
| sealed5-009 | 1 | - | - | - |
| sealed5-012 | 3 | - | - | B45,B52 |
| sealed5-014 | 2 | B49,B50 | B49,B50 | - |
| sealed5-015 | 3 | B48 | B46,B48,B51 | B48 |
| sealed5-018 | 2 | B48,B50 | B48,B50 | B48,B50 |
| sealed5-020 | 2 | B48 | B48 | B48 |
| sealed5-022 | 2 | B50 | B50 | B50 |
| sealed5-024 | 1 | B47 | - | B47 |
| sealed5-025 | 3 | B48,B51 | B48,B51 | B48,B52 |
| sealed5-027 | 3 | B47 | B47,B49 | B47,B52 |
| sealed5-030 | 3 | B47 | B45,B47 | B45,B46,B47 |
| sealed5-032 | 3 | - | B51 | - |
| sealed5-035 | 1 | - | - | - |
| sealed5-037 | 2 | - | - | - |
| sealed5-038 | 3 | B48,B50 | B48,B50,B51 | B48,B50 |
| sealed5-039 | 2 | B49 | B47 | B47 |
