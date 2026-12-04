# Four conditions - `sealed4-qa4` (40 scenarios)

| metric | A (hybrid_obs) | B (llm) | C (hybrid_obs) | D (hybrid_obs) |
|---|---|---|---|---|
| triggered_per_100 | 4.357 | 3.214 | 4.357 | 4.357 |
| correct_reports_per_100 | 3.286 | 1.643 | 2.857 | 2.857 |
| precision | 0.529 | 0.92 | 0.25 | 0.93 |
| recall | 0.43 | 0.215 | 0.374 | 0.374 |
| distinct_claims | 87 | 25 | 160 | 43 |
| mean_actions_to_first_correct_report | 15.3 | 21.8 | 22.48 | 22.48 |
| llm_calls | 0 | 1549 | 1400 | 1596 |
| llm_cost_usd | 0.0 | 142.845 | 131.909 | 146.884 |
| usd_per_correct_report | 0.0 | 6.211 | 3.298 | 3.672 |
| seconds | 310.5 | 10397.4 | 7436.0 | 8477.6 |
| correct_reports_per_hour | 533.33 | 7.96 | 19.37 | 16.99 |
| replay_actions | 0 | 2120 | 0 | 2014 |
| episodes_with_native_bug_triggered | 40 | 35 | 40 | 40 |

## Hypotheses
```json
{
 "H2_recall_AuC_minus_A": {
  "point": 0.065,
  "ci95": [
   0.027,
   0.109
  ],
  "bug_instances_only_C": 7,
  "bug_instances_only_A": 13
 },
 "H3_precision_D_minus_C": {
  "point": 0.68,
  "ci95": [
   0.606,
   0.755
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
  "point": 0.425,
  "ci95": [
   0.175,
   0.675
  ]
 },
 "H1_triggered_per_100_hybrid_obs_vs_llm": {
  "n_pairs": 40,
  "diff_defects_per_100": 1.143,
  "ci95": [
   0.5,
   1.786
  ],
  "wins": 16,
  "losses": 2,
  "ties": 22,
  "verdict": "A better",
  "label": "pre-registered"
 }
}
```

## Unplanted candidates
```json
{
 "B": {
  "claims_reproducing_on_both_builds": 99,
  "examples": [
   "Activity log doesn't refresh after editing a task: the priority save (and earlier title edit) showed 'Task updated' but no new entry until reload.",
   "Activity panel does not refresh after saving a task edit: TF-11's status change shows a success toast but no 'TF-11 updated' entry, as with TF-10's title edit, ",
   "Activity panel does not refresh after saving a task edit: TF-9's title change shows “Task updated”, but the newest entry remains “TF-10 bulk-updated 09:07”.",
   "After changing TF-12's status to In Progress in the edit dialog, column headers stay stale (Backlog 1 despite \"No tasks\") and the activity log records no update",
   "After changing TF-14 from Backlog to In Progress in the edit dialog, column badges stay stale (Backlog 6, In Progress 2 despite three cards), and the activity l",
   "After changing TF-14 from Backlog to In Progress, column badges don't update: Backlog stays 7 and In Progress stays 1, instead of 6 and 2.",
   "After changing TF-15's status from Backlog to In Progress in the edit dialog, column counts stay stale (Backlog 5, In Progress 6) although the card moved; Activ",
   "After changing TF-15's status in the dialog, column badges stay stale: Backlog reads 5 with 4 cards shown, though In Progress should now read 2.",
   "After changing TF-16 from Backlog to In Progress in the edit dialog, column count badges stay stale (4/3 instead of 3/4) and no activity entry is logged.",
   "After changing TF-16's status to In Progress in the edit dialog, column count badges stay stale: Backlog reads 4 but shows only 3 cards (TF-17, TF-4, TF-9).",
   "After changing TF-2's status in the edit dialog, column badges stay stale (Backlog 4 vs 3 cards, In Progress 3 vs 4) and the activity log records no update.",
   "After changing TF-3 from In Progress to Blocked in the dialog, the board isn't refreshed properly: badges stay In Progress 1 and Blocked 5 (should be 0 and 6), ",
   "After changing TF-3 from In Progress to Blocked in the edit dialog, it remains visible despite the active In Progress filter, instead of leaving the filtered vi",
   "After changing TF-4 from Backlog to In Progress, the view stays stale: badges remain Backlog 7/In Progress 1 (expected 6/2), Backlog filter still shows TF-4, an",
   "After changing TF-4 from In Progress to Blocked in the dialog, the board is stale: column badges still show In Progress 2, Blocked 1 (should be 1 and 2), and TF",
   "After changing TF-6 from Backlog to In Progress in the edit dialog, column badges stay stale (In Progress shows 2 with three cards) and no activity entry is log",
   "After changing TF-6 from Backlog to In Progress in the edit dialog, column counts stay stale (Backlog 8, In Progress 2) instead of becoming 7 and 3.",
   "After changing TF-6 from Backlog to In Progress via the edit dialog, column badges stay 6 and 1 (should be 5 and 2) and the activity log gets no TF-6 update ent",
   "After changing TF-6 from In Progress to Blocked via the edit dialog, the board is stale: column counts stay In Progress 5 and Blocked 1 (should be 4 and 2), the",
   "After changing TF-6's status in the edit dialog, column badges stay stale: Backlog 4 for 3 cards, In Progress 1 for 2. (Git log mentions a stale-badges bug; thi",
   "After changing TF-8's status in the edit dialog, with no search or filter, column badges and activity don't refresh: Backlog shows 7 for 6 cards, In Progress 0 ",
   "After changing a task's status in the edit dialog (TF-14, Backlog to In Progress), column count badges stay stale: Backlog shows 2 with 1 card, In Progress 4 wi",
   "After changing a task's status in the edit dialog, column count badges and activity log don't refresh: Backlog shows 4 with 3 cards, In Progress 4 with 5.",
   "After changing a task's status in the edit dialog, column count badges don't update: In Progress shows 4 cards with badge 3, Backlog badge stays 7.",
   "After changing a task's status in the edit dialog, column count badges stay stale: Backlog reads 6 with 5 cards, In Progress reads 2 with 3 cards."
  ]
 },
 "D": {
  "claims_reproducing_on_both_builds": 129,
  "examples": [
   "A long search term makes the search chip not truncate: it overflows past the board edge under the Activity panel and squeezes filter pills, wrapping 'In Progres",
   "A long search term makes the search chip overflow untruncated: filter buttons are squeezed ('In Progress' wraps) and the bulk-update controls are pushed out of ",
   "Activity panel does not log task updates: TF-1 priority save (and earlier TF-12 status change) showed 'Task updated' but no activity entry appeared.",
   "After moving TF-15 to In Progress, column counts stay Backlog 5 and In Progress 4, but the columns actually show 4 and 5 cards.",
   "After moving TF-15, column badges still show Backlog 6 and In Progress 3, though In Progress visibly holds four cards (TF-10, TF-5, TF-11, TF-15).",
   "After saving TF-12's status change, column counts are stale: Backlog shows 5 with 4 cards, In Progress shows 2 with 3 cards.",
   "After saving TF-16's status change, column counts are stale: Backlog shows 5 with 4 cards, In Progress shows 4 with 5 cards. Activity also lacks an update entry",
   "Before filtering, after TF-15 moved and TF-7 was edited, column headers stayed stale (Backlog 5 with 4 cards, In Progress 4 with 5) and activity omitted both up",
   "Board isn't re-sorted after editing priority: TF-10, changed to HIGH, stayed below MEDIUM and LOW cards until applying a filter moved it to top.",
   "Clicking the Board nav link cleared both the active search 'üNÏCÖDÉ' and the Backlog status filter, although Board navigation should preserve search and filter.",
   "Clicking the Board nav link cleared both the search term 'ACCESSIBILITY' and the Backlog filter, although it should keep search and filter.",
   "Clicking the Board nav link cleared the active search \"QUOTED\" and Backlog status filter, although Board navigation should preserve search and filter.",
   "Clicking the Board nav link cleared the active search \"ROADMAP\" and Backlog filter, although the Board action should keep search and filter.",
   "Clicking the Board nav link cleared the active search and Backlog status filter, although it should keep search and filter while only closing dialogs.",
   "Clicking the Board nav link clears the active Backlog status filter, although this action should close the dialog while keeping search and filter.",
   "Clicking the Board nav link clears the active Backlog status filter, although this action should only close the dialog and keep search/filter.",
   "Clicking the Board nav link clears the active search (\"PRICING\" box and chip gone), although it should only close the dialog and keep search/filter.",
   "Clicking the Board nav link clears the active search (ONBOARDING text and chip gone), although this action should close the dialog while keeping search/filter.",
   "Clicking the Board nav link clears the active search (also filter at action 14), although Board navigation should keep search/filter.",
   "Clicking the Board nav link clears the active search (and at action 13 also the Backlog filter), although it should keep search/filter and only close dialogs.",
   "Clicking the Board nav link clears the active search (and earlier at action 13, the Backlog filter), although Board navigation should preserve search and filter",
   "Clicking the Board nav link clears the active search (and, at action 13, the Backlog filter too), although Board navigation should keep search/filter.",
   "Clicking the Board nav link clears the active search (and, at action 13, the Backlog filter), although Board navigation should keep search and filter.",
   "Clicking the Board nav link clears the active search (and, at action 13, the Backlog filter), although this action is described as keeping search/filter.",
   "Clicking the Board nav link clears the active search (and, at action 13, the status filter too), although Board navigation should keep search and filter."
  ]
 }
}
```
