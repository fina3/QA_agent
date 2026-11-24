# Design decisions (ADR log)

## ADR-1: DQN over structured observations, not screenshot-based large-model RL

**Context.** The brief forbids GPUs, paid model APIs and hosted inference, and requires *actual*
reinforcement learning (a policy updated from experience) rather than a prompted agent.

**Decision.** A small MLP (64x64) trained with Stable-Baselines3 DQN on CPU. The policy reads a
67-feature vector extracted from an allow-listed public UI state (board counts, dialog/filter/search
state, current-task attributes, own action history). It selects one of 18 semantic actions, and
Playwright turns that action into real clicks and typing.

**Why.**
- *Compute.* A 67→64→64→18 MLP trains at ~1,100 env steps/s on two CPU threads (150k steps in ~2 min).
  A screenshot encoder or VLM would need GPUs, or be far too slow, to learn from thousands of episodes.
- *Discrete, safe action space.* DQN natively handles `Discrete(18)`. No coordinates and no free text
  mean the policy cannot navigate off-origin or run arbitrary code.
- *Attributable learning.* Rewards come from an independent oracle; with a vector observation it is
  auditable that no oracle or mutation information leaks in (tests/unit/test_boundaries.py).
- *Honesty constraint.* The model does **not** interpret pixels. Screenshots and traces are evidence
  for humans only.

**Consequences.** The policy can only learn regularities that the vector expresses. Purely visual
defects (B14 overflow) are found because a semantic action produces them and the *oracle* measures
DOM geometry, not because the policy "sees" them.

## ADR-2: Two-tier execution (fast in-process adapter + real browser)
The fast adapter runs the **same backend code** (`app/backend/domain_rules.py`) in-process on
SQLite `:memory:`, plus a hand port of the React client state logic. Parity is tested against
real Chromium on 100 deterministic sequences (`make test-parity`): 0 state, observation or domain
fingerprint mismatches. Browser-only behaviour (CSS overflow, Escape key handling) is not modelled
and is documented as such.

## ADR-3: Oracle = independent reference model + probe-based localisation + replay confirmation
`bugscout/oracle/reference_model.py` re-implements the contract without importing app code. A
discrepancy is reported only when an **observed** output disagrees with the contract. Read-only
probes of the public API (and a trusted DB pre-image for single-task edits/undo) are used only to
*name* an observed discrepancy. After any discrepancy the reference resyncs to the actual state, so
one root cause does not cascade. Each new fingerprint is confirmed by replaying the action prefix
from a fresh reset: immediately in the fast adapter, at episode end in the browser.

## ADR-4: Fingerprints are contract-level, not screenshot hashes
`contract.workflow.field` (e.g. `edit.persistence.status`). Field provenance (which workflow last
wrote a field, or decided a task's existence) names data discrepancies. Multi-bug random episodes
check that this yields exactly one fingerprint per root cause (`tools/combo_check.py`: 0
misattributions in 2,000 episodes; one live-run misattribution was found and fixed, see
RESULTS.md).

## ADR-5: Vanilla DQN + invalid-action penalty (no masking algorithm)
SB3 DQN does not consume masks. Invalid actions are no-ops with −0.2 reward. Baselines use the
public mask; DQN is evaluated unmasked. After training, the greedy DQN's valid-action fraction is ≥0.999.

## ADR-6: Frontend shipped prebuilt
`app/frontend/dist` (160 KB) is committed so Devbox workers need only Python + Chromium.
`make frontend` rebuilds it; `tsc --strict --noUnusedLocals` is the frontend lint/type gate.

## ADR-7: Observation schema v2 (tuned on train/validation only)
v1 (58 features, last action one-hot) gave a greedy policy no way to know what it had already
tried. v2 replaces that with per-action "tried this episode" flags plus a last-category one-hot
(67 features). The change was made after **validation** results only, before the sealed split was
ever evaluated. It is logged in `configs/frozen_candidates.yaml` (`contamination_log`).
