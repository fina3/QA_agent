# Curated example evidence (sanitized, labelled)

Everything here comes from real runs on 2026-11-24. Nothing is synthetic, and nothing is "live".

| file | what | source run |
|---|---|---|
| `live_sealed_run/` | REPORT, summary, manifest, workers, episodes, findings | LIVE Namespace Devboxes, `20261124T040828Z_devbox-sealed-live_fe011a` |
| `trace_sealed_dqn.zip` | Playwright trace of one sealed episode with verified findings (`npx playwright show-trace trace_sealed_dqn.zip`) | same, worker w00 |
| `live_devbox_demo/` | streamed live episode on Devbox `bugscout-demo-4fd738`: steps, findings, screenshots, log | sealed-026, `dqn_s222` |
| `backup_replay/backup_replay_sealed-026_dqn_s222.webm` | **REPLAY** (recorded locally, not live) of the same scenario/policy, for when a live demo is unavailable | local Chromium |
| `backup_replay/run/` | that replay's findings and screenshots | local |
| `phase0_devbox_probe/` | Phase 0: screenshot + parity report produced on Devbox `bugscout-probe-0` | Devbox |
| `parity.json`, `reachability.json` | 100-sequence fast/browser parity; red/green witnesses | local |
| `training_curves_s222.png`, `dashboard*.png`, `taskflow_board.png` | plots/screens rendered from the run files | local |
| `models/dqn_s{111,222,333}.zip` | frozen candidates (hashes in `configs/frozen_candidates.yaml`) | training runs |

The demo scenario sealed-026 was **chosen** because the frozen DQN found 3 defects there in the
live evaluation. It shows the mechanics; it does not represent the average. For the average, see
`live_sealed_run/REPORT.md`.
