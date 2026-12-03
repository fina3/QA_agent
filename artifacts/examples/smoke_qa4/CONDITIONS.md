# Four conditions - `smoke-qa4` (2 scenarios)

| metric | A (hybrid_obs) | B (llm) | C (hybrid_obs) | D (hybrid_obs) |
|---|---|---|---|---|
| triggered_per_100 | 1.429 | 4.286 | 1.429 | 1.429 |
| correct_reports_per_100 | 1.429 | 4.286 | 1.429 | 1.429 |
| precision | 0.5 | 1.0 | 0.111 | 1.0 |
| recall | 0.167 | 0.5 | 0.167 | 0.167 |
| distinct_claims | 2 | 3 | 9 | 1 |
| mean_actions_to_first_correct_report | 12.0 | 14.0 | 14.0 | 14.0 |
| llm_calls | 0 | 82 | 70 | 80 |
| llm_cost_usd | 0.0 | 7.719 | 6.655 | 7.47 |
| usd_per_correct_report | 0.0 | 2.573 | 6.655 | 7.47 |
| seconds | 12.6 | 579.3 | 378.7 | 437.2 |
| correct_reports_per_hour | 285.71 | 18.64 | 9.51 | 8.23 |
| replay_actions | 0 | 110 | 0 | 86 |
| episodes_with_native_bug_triggered | 1 | 1 | 1 | 1 |

## Hypotheses
```json
{
 "H2_recall_AuC_minus_A": {
  "point": 0.0,
  "ci95": [
   0.0,
   0.0
  ],
  "bug_instances_only_C": 0,
  "bug_instances_only_A": 0
 },
 "H3_precision_D_minus_C": {
  "point": 0.889,
  "ci95": [
   0.667,
   0.889
  ]
 },
 "H3_recall_D_minus_C": {
  "point": 0.0,
  "ci95": [
   0.0,
   0.0
  ]
 },
 "H4_correct_reports_per_scenario_D_minus_B": {
  "point": -1.0,
  "ci95": [
   -2.0,
   0.0
  ]
 },
 "H1_triggered_per_100_hybrid_obs_vs_llm": {
  "n_pairs": 2,
  "diff_defects_per_100": -2.857,
  "ci95": [
   -5.714,
   0.0
  ],
  "wins": 0,
  "losses": 1,
  "ties": 1,
  "verdict": "inconclusive",
  "label": "exploratory"
 }
}
```

## Unplanted candidates
```json
{
 "B": {
  "claims_reproducing_on_both_builds": 7,
  "examples": [
   "A long search term makes the active-search chip overflow the board, clipped at the activity panel, and squeezes the status filter chips so \"In Progress\" wraps.",
   "After changing TF-3 from Done to Backlog in the edit dialog, column badges stay Backlog 4 and Done 1 (expected 5 and 0), and no TF-3 activity entry appears.",
   "After changing a task's status in the edit dialog, column badges and activity are not refreshed: TF-14 moved Backlog to In Progress, yet badges stay 5/1 (expect",
   "Column count badges ignore the active search: with \"privacy\" searched they show 2/5/1/1 while only one card (In Progress) is displayed and other columns say \"No",
   "During search, column count badges ignore the filter: Backlog shows 3 with one visible card; In Progress 1, Blocked 1, Done 4 show “No tasks”.",
   "Editing a task (TF-6 title change) saves and shows “Task updated” but adds no activity log entry, unlike create, duplicate, delete, restore and bulk update.",
   "Saving a task edit or status change shows “Task updated” but leaves the activity log (and, after status changes, column count badges) stale until reload."
  ]
 },
 "D": {
  "claims_reproducing_on_both_builds": 7,
  "examples": [
   "Clicking the Board nav link cleared the active search text and chip, although this action is specified to close dialogs while keeping search/filter.",
   "Clicking the Board nav link clears the active search (and, at action 13, the Backlog filter), although it should only close dialogs and keep search/filter.",
   "Clicking the Board nav link resets the active search query and Backlog status filter, although it should only close dialogs and keep both.",
   "Column count badges ignore the active search: Backlog, In Progress and Blocked show 3, 3, 2 despite 'No tasks'; Done shows 2 with one card.",
   "Column counts go stale after changing status via the edit dialog: Backlog shows 4 with 3 cards; In Progress shows 2 with 3 cards.",
   "In Progress column count badge is stale after a status change: it shows 3 while four cards (TF-4, TF-1, TF-5, TF-12) are listed.",
   "Layout: a long search query isn't truncated in the search chip; it overflows the toolbar, wraps \"In Progress\", and pushes the selected count, bulk-status dropdo"
  ]
 }
}
```
