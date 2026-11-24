# Limitations

- **RL does not beat the heuristic** on held-out templates (fast or browser) and is inconclusive vs
  random in the browser. Seed variance is large (sealed fast: 1.00–2.64 defects/100).
- **One application, synthetic defects.** All 20 defects are author-injected into one app with known
  contracts. Results say nothing about finding unknown bugs in arbitrary software.
- **The oracle is hand-written for TaskFlow.** Attribution uses heuristic provenance rules. It was
  validated on single- and multi-bug random episodes (0 misattributions in 2,000), but the live run
  still exposed one misattribution (fixed; see RESULTS.md). Other untested combinations may exist.
- **The fast adapter's client model is a hand port** of the React logic; parity holds on 100
  sequences, but it is not proven equivalent. CSS and keyboard behaviour is not modelled, so the
  simulator cannot credit B14/B16.
- **Small held-out set.** The sealed set has 40 scenarios and 7 templates, and it is now used
  (contaminated for further tuning).
- **Checkpoint selection bias** on validation (30 checkpoints per seed vs untuned baselines).
- **Prototype secrets handling.** The sealed manifest and catalog are in-repo; isolation of
  mutation knowledge is in-process (types and import rules), not a process/user boundary, in the fast
  adapter.
- **Devbox constraints.** No CLI TTL flag (coordinator-enforced). Size S only; no egress policy was
  configured for workers (they need PyPI and the PyTorch index during bootstrap). Dollar cost is not
  known and not estimated.
- **No macOS desktop showcase**, PPO comparison, curriculum or contextual bandit (optional items).
